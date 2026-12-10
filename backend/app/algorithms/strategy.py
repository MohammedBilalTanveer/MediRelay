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
from dataclasses import dataclass
from datetime import date

from app.algorithms.enums import (
    CandidateStatus,
    ProcurementRecommendationStatus,
    ReasonCode,
    StrategyCode,
)
from app.algorithms.procurement import ProcurementRecommendation, recommend_procurement
from app.algorithms.redistribution import (
    DonorCandidate,
    DonorInput,
    FacilityInfo,
    MedicineInfo,
    PairData,
    RedistributionResult,
    find_redistribution_options,
)
from app.algorithms.strategy_inbound import (
    arrival_date,
    order_event,
    transfer_events,
    with_inbound,
)
from app.algorithms.strategy_types import (
    PlanProcurement,
    PlanTransfer,
    StrategyPlan,
    StrategyResult,
)
from app.algorithms.types import InboundEvent, Policy

__all__ = [
    "PLAN_LABELS",
    "PlanProcurement",
    "PlanTransfer",
    "StrategyPlan",
    "StrategyResult",
    "compare_strategies",
]

PLAN_LABELS: dict[StrategyCode, str] = {
    StrategyCode.A_SINGLE_DONOR: "Single donor transfer",
    StrategyCode.B_MULTI_DONOR: "Multi-donor transfer",
    StrategyCode.C_TRANSFER_PLUS_PROCUREMENT: "Transfers + procurement",
    StrategyCode.D_PROCUREMENT_ONLY: "Procurement only",
}


def _plan_procurement(rec: ProcurementRecommendation) -> PlanProcurement | None:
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


def _rank(plan: StrategyPlan) -> tuple[int, int, int, int, date, str]:
    """ST3: least unmet, least procurement, fewest donors, earliest latest arrival, plan code."""
    return (
        plan.projected_unmet_units_after,
        plan.procurement.suggested_quantity if plan.procurement else 0,
        plan.donors_used,
        0 if plan.latest_arrival_date is not None else 1,
        plan.latest_arrival_date or date.max,
        plan.code.value,
    )


# ---------------------------------------------------------------------------
# Plan construction for one recipient and medicine
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _StrategyInputs:
    as_of: date
    recipient: FacilityInfo
    recipient_data: PairData
    medicine: MedicineInfo
    policy: Policy
    horizon_days: int | None

    def redistribute(self, data: PairData, pool: Sequence[DonorInput]) -> RedistributionResult:
        return find_redistribution_options(
            as_of=self.as_of,
            recipient=self.recipient,
            recipient_data=data,
            medicine=self.medicine,
            donors=pool,
            policy=self.policy,
            horizon_days=self.horizon_days,
        )

    def procurement_for(self, candidates: Sequence[DonorCandidate]) -> ProcurementRecommendation:
        """PR1-PR5 for the remainder, counting chosen transfers as hypothetical inbound (ST1 C)."""
        data = self.recipient_data
        return recommend_procurement(
            as_of=self.as_of,
            batches=data.batches,
            consumption=data.consumption,
            inbound=(*data.inbound, *transfer_events(candidates)),
            supplier_options=data.supplier_options,
            policy=self.policy,
        )


@dataclass(frozen=True, slots=True)
class _Baseline:
    """The recipient before any plan: its R1-R7 result, gap and stockout date."""

    result: RedistributionResult
    data_missing: bool

    @property
    def gap(self) -> int:
        return self.result.recipient.recipient_gap

    @property
    def stockout(self) -> date | None:
        return self.result.recipient.projected_stockout_date

    def infeasible_transfer_codes(self) -> tuple[ReasonCode, ...]:
        """Why no transfer plan exists: recipient blockers, else every donor's rejection reasons."""
        if self.result.reason_codes and (self.data_missing or self.gap == 0):
            return self.result.reason_codes
        rejected = [code for c in self.result.candidates for code in c.reason_codes]
        return tuple(dict.fromkeys(rejected)) or (ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY,)


def _greedy_donors(
    inputs: _StrategyInputs, baseline: _Baseline, donors: Sequence[DonorInput]
) -> list[DonorCandidate]:
    """ST1 B: take the best feasible donor, add it as hypothetical inbound, re-rank the rest."""
    chosen: list[DonorCandidate] = []
    pool = list(donors)
    while pool and not baseline.data_missing:
        round_result = (
            baseline.result
            if not chosen
            else inputs.redistribute(
                with_inbound(inputs.recipient_data, transfer_events(chosen)), pool
            )
        )
        best = next(
            (c for c in round_result.candidates if c.status is CandidateStatus.FEASIBLE), None
        )
        if best is None:
            break
        chosen.append(best)
        pool = [d for d in pool if d.facility.facility_id != best.donor.facility_id]
    return chosen


def _outcome_after(
    inputs: _StrategyInputs, baseline: _Baseline, events: Sequence[InboundEvent]
) -> tuple[int, date | None]:
    """Recipient gap and stockout date once the plan's hypothetical inbound arrives (P4)."""
    if baseline.data_missing:
        return baseline.gap, baseline.stockout
    after = inputs.redistribute(with_inbound(inputs.recipient_data, events), ()).recipient
    return after.recipient_gap, after.projected_stockout_date


def _feasible_plan(
    inputs: _StrategyInputs,
    baseline: _Baseline,
    code: StrategyCode,
    candidates: Sequence[DonorCandidate],
    procurement: PlanProcurement | None,
    procurement_codes: Sequence[ReasonCode] = (),
) -> StrategyPlan:
    events = (*transfer_events(candidates), *(order_event(procurement) if procurement else ()))
    unmet, stockout = _outcome_after(inputs, baseline, events)
    transfers = tuple(
        PlanTransfer(
            donor=c.donor,
            quantity=c.transfer_quantity,
            estimated_arrival_date=arrival_date(c),
            batches=tuple(b for b in c.batches if b.quantity > 0),
            units_rescued_from_expiry=c.units_rescued_from_expiry,
        )
        for c in candidates
    )
    codes: list[ReasonCode] = [rc for c in candidates for rc in c.reason_codes]
    codes.extend(procurement_codes)
    if unmet > 0 and ReasonCode.PARTIAL_COVERAGE not in codes:
        codes.append(ReasonCode.PARTIAL_COVERAGE)
    if (
        baseline.stockout is not None
        and stockout is not None
        and transfers
        and all(t.estimated_arrival_date > baseline.stockout for t in transfers)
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
        procurement=procurement,
        projected_unmet_units_after=unmet,
        expiry_units_rescued=sum(t.units_rescued_from_expiry for t in transfers),
        is_preventive=stockout is None,
        reason_codes=tuple(dict.fromkeys(codes)),
    )


def _infeasible_plan(
    baseline: _Baseline, code: StrategyCode, codes: Sequence[ReasonCode]
) -> StrategyPlan:
    return StrategyPlan(
        code=code,
        label=PLAN_LABELS[code],
        feasible=False,
        transfers=(),
        total_transfer_units=0,
        donors_used=0,
        latest_arrival_date=None,
        procurement=None,
        projected_unmet_units_after=baseline.gap,
        expiry_units_rescued=0,
        is_preventive=False,
        reason_codes=tuple(dict.fromkeys(codes)),
    )


def _transfer_plans(
    inputs: _StrategyInputs,
    baseline: _Baseline,
    chosen: Sequence[DonorCandidate],
    transfer_codes: Sequence[ReasonCode],
) -> list[StrategyPlan]:
    """A uses the first chosen donor; B uses every chosen donor (ST1)."""
    if not chosen:
        return [
            _infeasible_plan(baseline, StrategyCode.A_SINGLE_DONOR, transfer_codes),
            _infeasible_plan(baseline, StrategyCode.B_MULTI_DONOR, transfer_codes),
        ]
    return [
        _feasible_plan(inputs, baseline, StrategyCode.A_SINGLE_DONOR, chosen[:1], None),
        _feasible_plan(inputs, baseline, StrategyCode.B_MULTI_DONOR, chosen, None),
    ]


def _procurement_plan(
    inputs: _StrategyInputs,
    baseline: _Baseline,
    code: StrategyCode,
    chosen: Sequence[DonorCandidate],
    recommendation: ProcurementRecommendation,
    infeasible_codes: Sequence[ReasonCode],
) -> StrategyPlan:
    """C (chosen transfers + order) or D (order only, `chosen` empty)."""
    procurement = _plan_procurement(recommendation)
    if procurement is None:
        return _infeasible_plan(baseline, code, infeasible_codes)
    return _feasible_plan(inputs, baseline, code, chosen, procurement, recommendation.reason_codes)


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
    inputs = _StrategyInputs(as_of, recipient, recipient_data, medicine, policy, horizon_days)
    base = inputs.redistribute(recipient_data, donors)
    baseline = _Baseline(base, data_missing=ReasonCode.DATA_INSUFFICIENT in base.reason_codes)
    chosen = _greedy_donors(inputs, baseline, donors)
    transfer_codes = baseline.infeasible_transfer_codes()

    plans = _transfer_plans(inputs, baseline, chosen, transfer_codes)
    # C: B's transfers count as hypothetical inbound when sizing the remainder (ST1).
    if chosen:
        rec_c = inputs.procurement_for(chosen)
        plans.append(
            _procurement_plan(
                inputs,
                baseline,
                StrategyCode.C_TRANSFER_PLUS_PROCUREMENT,
                chosen,
                rec_c,
                rec_c.reason_codes,
            )
        )
    else:
        plans.append(
            _infeasible_plan(baseline, StrategyCode.C_TRANSFER_PLUS_PROCUREMENT, transfer_codes)
        )
    rec_d = inputs.procurement_for(())
    plans.append(
        _procurement_plan(
            inputs, baseline, StrategyCode.D_PROCUREMENT_ONLY, (), rec_d, rec_d.reason_codes
        )
    )

    feasible = [p for p in plans if p.feasible]
    recommended = min(feasible, key=_rank).code if feasible else None
    reasons = list(base.reason_codes)
    if recommended is None:
        reasons.extend(c for p in plans for c in p.reason_codes)
    return StrategyResult(
        as_of=as_of,
        recipient=base.recipient,
        plans=tuple(plans),
        recommended_plan_code=recommended,
        reason_codes=tuple(dict.fromkeys(reasons)),
        warnings=tuple({w.code: w for w in [*base.warnings, *rec_d.warnings]}.values()),
    )
