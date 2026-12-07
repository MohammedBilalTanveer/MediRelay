"""ST1-ST3 strategy comparison (strategy-baseline-1.0.0, DOMAIN_RULES section 11).

Pure: standard library plus the other pure algorithm modules. No DB, IO, clock or randomness.
It composes the existing engines instead of re-deriving their rules:

* donor feasibility, quantities and R4 checks come from `find_redistribution_options`;
* procurement quantities come from `recommend_procurement`;
* "what if these units arrive" is modelled by appending hypothetical confirmed inbound events
  (a simulated-dispatched transfer line per donor batch, a confirmed supplier shipment for the
  order) to the recipient's own inbound list, so the single projection engine (P4) answers every
  question about the recipient and no rule is duplicated here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date

from app.algorithms.enums import (
    AlgorithmVersion,
    CandidateStatus,
    InboundSourceType,
    ProcurementRecommendationStatus,
    ReasonCode,
    ShipmentStatus,
    StrategyCode,
    TransferStatus,
)
from app.algorithms.procurement import ProcurementRecommendation, recommend_procurement
from app.algorithms.redistribution import (
    BatchAllocation,
    DonorCandidate,
    DonorInput,
    FacilityInfo,
    MedicineInfo,
    PairData,
    RecipientSummary,
    RedistributionResult,
    find_redistribution_options,
)
from app.algorithms.types import DomainWarning, InboundEvent, Policy, SupplierOption

PLAN_LABELS: dict[StrategyCode, str] = {
    StrategyCode.A_SINGLE_DONOR: "Single donor transfer",
    StrategyCode.B_MULTI_DONOR: "Multi-donor transfer",
    StrategyCode.C_TRANSFER_PLUS_PROCUREMENT: "Transfers + procurement",
    StrategyCode.D_PROCUREMENT_ONLY: "Procurement only",
}


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PlanTransfer:
    donor: FacilityInfo
    quantity: int
    estimated_arrival_date: date
    batches: tuple[BatchAllocation, ...]  # only batches with quantity > 0
    units_rescued_from_expiry: int


@dataclass(frozen=True, slots=True)
class PlanProcurement:
    raw_quantity: int
    suggested_quantity: int
    supplier: SupplierOption | None
    estimated_arrival_date: date | None  # None when the lead time is unknown (PR1)


@dataclass(frozen=True, slots=True)
class StrategyPlan:
    code: StrategyCode
    label: str
    feasible: bool
    transfers: tuple[PlanTransfer, ...]
    total_transfer_units: int
    donors_used: int
    latest_arrival_date: date | None  # latest transfer arrival; procurement has its own date
    procurement: PlanProcurement | None
    projected_unmet_units_after: int
    expiry_units_rescued: int
    is_preventive: bool
    reason_codes: tuple[ReasonCode, ...]


@dataclass(frozen=True, slots=True)
class StrategyResult:
    as_of: date
    recipient: RecipientSummary
    plans: tuple[StrategyPlan, ...]  # always A, B, C, D
    recommended_plan_code: StrategyCode | None  # None only when no plan is feasible
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]
    algorithm_version: AlgorithmVersion = AlgorithmVersion.STRATEGY


# ---------------------------------------------------------------------------
# Hypothetical inbound
# ---------------------------------------------------------------------------


def _transfer_events(candidates: Sequence[DonorCandidate]) -> tuple[InboundEvent, ...]:
    """Each chosen donor batch becomes a confirmed transfer line arriving on its arrival date."""
    events: list[InboundEvent] = []
    for c in candidates:
        assert c.estimated_arrival_date is not None  # noqa: S101 - feasible implies a route
        for b in c.batches:
            if b.quantity <= 0:
                continue
            events.append(
                InboundEvent(
                    source_type=InboundSourceType.TRANSFER,
                    source_id=f"strategy:{c.donor.facility_id}",
                    reference_code=f"strategy:{c.donor.code}",
                    quantity=b.quantity,
                    expected_arrival_date=c.estimated_arrival_date,
                    transfer_status=TransferStatus.DISPATCHED_SIMULATED,
                    expires_on=b.expires_on,
                    lot_key=b.batch_id,
                )
            )
    return tuple(events)


def _order_event(proc: PlanProcurement) -> tuple[InboundEvent, ...]:
    if proc.suggested_quantity <= 0 or proc.estimated_arrival_date is None:
        return ()  # nothing ordered, or no arrival date to project (PR1)
    return (
        InboundEvent(
            source_type=InboundSourceType.SUPPLIER_SHIPMENT,
            source_id="strategy:procurement",
            reference_code="strategy:procurement",
            quantity=proc.suggested_quantity,
            expected_arrival_date=proc.estimated_arrival_date,
            shipment_status=ShipmentStatus.CONFIRMED,
        ),
    )


def _with_inbound(data: PairData, events: Sequence[InboundEvent]) -> PairData:
    return replace(data, inbound=(*data.inbound, *events))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def compare_strategies(
    *,
    as_of: date,
    recipient: FacilityInfo,
    recipient_data: PairData,
    medicine: MedicineInfo,
    donors: Sequence[DonorInput],
    policy: Policy,
    horizon_days: int | None = None,
) -> StrategyResult:
    """ST1-ST3: four plans (A, B, C, D) for one recipient and medicine, plus a recommendation."""

    def redistribute(data: PairData, pool: Sequence[DonorInput]) -> RedistributionResult:
        return find_redistribution_options(
            as_of=as_of,
            recipient=recipient,
            recipient_data=data,
            medicine=medicine,
            donors=pool,
            policy=policy,
            horizon_days=horizon_days,
        )

    base = redistribute(recipient_data, donors)
    summary = base.recipient
    baseline_gap = summary.recipient_gap
    baseline_stockout = summary.projected_stockout_date
    data_missing = ReasonCode.DATA_INSUFFICIENT in base.reason_codes

    # ST1 B: greedy over ranked feasible candidates, earlier allocations as hypothetical inbound.
    chosen: list[DonorCandidate] = []
    pool = list(donors)
    first_round = base
    while pool and not data_missing:
        round_result = (
            first_round
            if not chosen
            else redistribute(_with_inbound(recipient_data, _transfer_events(chosen)), pool)
        )
        best = next(
            (c for c in round_result.candidates if c.status is CandidateStatus.FEASIBLE), None
        )
        if best is None:
            break
        chosen.append(best)
        pool = [d for d in pool if d.facility.facility_id != best.donor.facility_id]

    def after(events: Sequence[InboundEvent]) -> tuple[int, date | None]:
        if data_missing:
            return baseline_gap, baseline_stockout
        r = redistribute(_with_inbound(recipient_data, events), ()).recipient
        return r.recipient_gap, r.projected_stockout_date

    def procurement_for(candidates: Sequence[DonorCandidate]) -> ProcurementRecommendation:
        return recommend_procurement(
            as_of=as_of,
            batches=recipient_data.batches,
            consumption=recipient_data.consumption,
            inbound=(*recipient_data.inbound, *_transfer_events(candidates)),
            supplier_options=recipient_data.supplier_options,
            policy=policy,
        )

    def plan_procurement(rec: ProcurementRecommendation) -> PlanProcurement | None:
        if (
            rec.recommendation_status is ProcurementRecommendationStatus.NOT_COMPUTABLE
            or rec.net_requirement is None
            or rec.suggested_order_quantity is None
        ):
            return None
        return PlanProcurement(
            raw_quantity=rec.net_requirement,
            suggested_quantity=rec.suggested_order_quantity,
            supplier=rec.supplier,
            estimated_arrival_date=rec.estimated_arrival_date,
        )

    def infeasible_codes() -> tuple[ReasonCode, ...]:
        if base.reason_codes and (data_missing or baseline_gap == 0):
            return base.reason_codes
        rejected: list[ReasonCode] = []
        for c in base.candidates:
            rejected.extend(c.reason_codes)
        return tuple(dict.fromkeys(rejected)) or (ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY,)

    def build(
        code: StrategyCode,
        candidates: Sequence[DonorCandidate],
        proc: PlanProcurement | None,
        proc_codes: Sequence[ReasonCode] = (),
    ) -> StrategyPlan:
        events = (*_transfer_events(candidates), *(_order_event(proc) if proc else ()))
        unmet, stockout = after(events)
        transfers = tuple(
            PlanTransfer(
                donor=c.donor,
                quantity=c.transfer_quantity,
                estimated_arrival_date=c.estimated_arrival_date,  # type: ignore[arg-type]
                batches=tuple(b for b in c.batches if b.quantity > 0),
                units_rescued_from_expiry=c.units_rescued_from_expiry,
            )
            for c in candidates
        )
        codes: list[ReasonCode] = [rc for c in candidates for rc in c.reason_codes]
        codes.extend(proc_codes)
        if unmet > 0 and ReasonCode.PARTIAL_COVERAGE not in codes:
            codes.append(ReasonCode.PARTIAL_COVERAGE)
        if (
            baseline_stockout is not None
            and stockout is not None
            and transfers
            and all(t.estimated_arrival_date > baseline_stockout for t in transfers)
        ):
            codes.append(ReasonCode.TRANSPORT_EXCEEDS_SHORTAGE_WINDOW)
        return StrategyPlan(
            code=code,
            label=PLAN_LABELS[code],
            feasible=True,
            transfers=transfers,
            total_transfer_units=sum(t.quantity for t in transfers),
            donors_used=len(transfers),
            latest_arrival_date=max((t.estimated_arrival_date for t in transfers), default=None),
            procurement=proc,
            projected_unmet_units_after=unmet,
            expiry_units_rescued=sum(t.units_rescued_from_expiry for t in transfers),
            is_preventive=stockout is None,
            reason_codes=tuple(dict.fromkeys(codes)),
        )

    def infeasible(code: StrategyCode, codes: Sequence[ReasonCode]) -> StrategyPlan:
        return StrategyPlan(
            code=code,
            label=PLAN_LABELS[code],
            feasible=False,
            transfers=(),
            total_transfer_units=0,
            donors_used=0,
            latest_arrival_date=None,
            procurement=None,
            projected_unmet_units_after=baseline_gap,
            expiry_units_rescued=0,
            is_preventive=False,
            reason_codes=tuple(dict.fromkeys(codes)),
        )

    plans: list[StrategyPlan] = []
    transfer_codes = infeasible_codes()
    plans.append(
        build(StrategyCode.A_SINGLE_DONOR, chosen[:1], None)
        if chosen
        else infeasible(StrategyCode.A_SINGLE_DONOR, transfer_codes)
    )
    plans.append(
        build(StrategyCode.B_MULTI_DONOR, chosen, None)
        if chosen
        else infeasible(StrategyCode.B_MULTI_DONOR, transfer_codes)
    )

    # C: B's transfers count as hypothetical inbound when sizing the remainder (ST1).
    rec_c = procurement_for(chosen)
    proc_c = plan_procurement(rec_c)
    if chosen and proc_c is not None:
        plans.append(
            build(StrategyCode.C_TRANSFER_PLUS_PROCUREMENT, chosen, proc_c, rec_c.reason_codes)
        )
    else:
        plans.append(
            infeasible(
                StrategyCode.C_TRANSFER_PLUS_PROCUREMENT,
                transfer_codes if not chosen else rec_c.reason_codes,
            )
        )

    rec_d = procurement_for(())
    proc_d = plan_procurement(rec_d)
    if proc_d is not None:
        plans.append(build(StrategyCode.D_PROCUREMENT_ONLY, (), proc_d, rec_d.reason_codes))
    else:
        plans.append(infeasible(StrategyCode.D_PROCUREMENT_ONLY, rec_d.reason_codes))

    # ST3
    def rank(p: StrategyPlan) -> tuple[int, int, int, int, date, str]:
        return (
            p.projected_unmet_units_after,
            p.procurement.suggested_quantity if p.procurement else 0,
            p.donors_used,
            0 if p.latest_arrival_date is not None else 1,
            p.latest_arrival_date or date.max,
            p.code.value,
        )

    feasible = [p for p in plans if p.feasible]
    recommended = min(feasible, key=rank).code if feasible else None

    reasons = list(base.reason_codes)
    if recommended is None:
        reasons.extend(c for p in plans for c in p.reason_codes)
    warnings = list(base.warnings)
    return StrategyResult(
        as_of=as_of,
        recipient=summary,
        plans=tuple(plans),
        recommended_plan_code=recommended,
        reason_codes=tuple(dict.fromkeys(reasons)),
        warnings=tuple({w.code: w for w in [*warnings, *rec_d.warnings]}.values()),
    )
