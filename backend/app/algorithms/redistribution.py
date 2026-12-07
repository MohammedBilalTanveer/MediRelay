"""R1-R8 redistribution engine (redistribution-1.0.0, DOMAIN_RULES section 10).

Pure: standard library plus the other pure algorithm modules. No DB, IO, clock or randomness.
Demand is only ever allocated to lots by the single FEFO projection engine (P4); this module
asks the engine "what would the recipient / donor consume" and never subtracts demand per batch.
Result and input types for this engine live here (the shared `types.py` is lead-owned).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.algorithms.demand import compute_demand_baseline
from app.algorithms.enums import (
    AlgorithmVersion,
    CandidateStatus,
    DataQualityStatus,
    FacilityStatus,
    ReasonCode,
    RouteStatus,
    StorageRequirement,
)
from app.algorithms.forecasting import select_supplier_option
from app.algorithms.inventory import (
    classify_inbound,
    inbound_arrivals,
    is_usable,
    quantity_breakdown,
    usable_lots,
)
from app.algorithms.projection import project_inventory
from app.algorithms.types import (
    Arrival,
    BatchState,
    ConsumptionRecord,
    DemandBaseline,
    DomainWarning,
    InboundEvent,
    Lot,
    Policy,
    ProjectionResult,
    QuantityBreakdown,
    SupplierOption,
)

MIN_HORIZON_DAYS = 7
MAX_HORIZON_DAYS = 90

_TOL = Decimal("1E-9")
_ZERO = Decimal(0)


def ceil_units(value: Decimal) -> int:
    """C3 ceil that ignores sub-1e-9 Decimal dust (1e-27 is 0, 10.0000000001 is 10)."""
    return math.ceil(value.quantize(_TOL))


def floor_units(value: Decimal) -> int:
    """C3 floor that ignores sub-1e-9 Decimal dust (9.99999999999 is 10)."""
    return math.floor(value.quantize(_TOL))


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class FacilityInfo:
    facility_id: str
    code: str
    status: FacilityStatus
    has_cold_chain_storage: bool


@dataclass(frozen=True, slots=True)
class RouteInfo:
    route_id: str
    transit_days: int
    cold_chain_capable: bool
    status: RouteStatus


@dataclass(frozen=True, slots=True)
class MedicineInfo:
    medicine_id: str
    storage_requirement: StorageRequirement
    presentation_verified: bool = True  # M4


@dataclass(frozen=True, slots=True)
class PairData:
    """All algorithm inputs of one (facility, medicine) pair."""

    batches: tuple[BatchState, ...] = ()
    consumption: tuple[ConsumptionRecord, ...] = ()
    inbound: tuple[InboundEvent, ...] = ()
    supplier_options: tuple[SupplierOption, ...] = ()


@dataclass(frozen=True, slots=True)
class DonorInput:
    facility: FacilityInfo
    route: RouteInfo | None  # donor -> recipient; None when no route row exists
    data: PairData


@dataclass(frozen=True, slots=True)
class RecipientInput:
    facility: FacilityInfo
    route: RouteInfo | None  # donor -> this recipient
    data: PairData


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BatchAllocation:
    batch_id: str
    batch_number: str
    expires_on: date
    available_quantity: int
    absorbable_units: int
    quantity: int


@dataclass(frozen=True, slots=True)
class DonorCandidate:
    donor: FacilityInfo
    status: CandidateStatus
    is_preventive: bool
    transfer_quantity: int
    route: RouteInfo | None
    estimated_transport_days: int | None
    estimated_arrival_date: date | None
    batches: tuple[BatchAllocation, ...]
    donor_usable_available_before: int
    donor_protected_quantity: int | None
    donor_surplus: int
    donor_usable_available_after: int
    units_rescued_from_expiry: int
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]


@dataclass(frozen=True, slots=True)
class RecipientSummary:
    facility: FacilityInfo
    usable_available_quantity: int
    adjusted_adc: Decimal | None
    projected_stockout_date: date | None
    recipient_gap: int
    horizon_days: int
    data_quality_status: DataQualityStatus


@dataclass(frozen=True, slots=True)
class RedistributionResult:
    as_of: date
    recipient: RecipientSummary
    candidates: tuple[DonorCandidate, ...]  # R7 order
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]
    algorithm_version: AlgorithmVersion = AlgorithmVersion.REDISTRIBUTION


@dataclass(frozen=True, slots=True)
class RecipientCandidate:
    """R8 row: one possible recipient for one at-risk donor batch."""

    recipient: FacilityInfo
    status: CandidateStatus
    is_preventive: bool
    transfer_quantity: int
    estimated_arrival_date: date | None
    absorbable_units: int
    recipient_gap: int
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]


@dataclass(frozen=True, slots=True)
class RecipientOptionsResult:
    as_of: date
    batch_id: str
    candidates: tuple[RecipientCandidate, ...]
    warnings: tuple[DomainWarning, ...]
    algorithm_version: AlgorithmVersion = AlgorithmVersion.REDISTRIBUTION


# ---------------------------------------------------------------------------
# Recipient analysis (R1, R2)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Recipient:
    info: FacilityInfo
    medicine: MedicineInfo
    as_of: date
    horizon: int
    policy: Policy
    quantities: QuantityBreakdown
    demand: DemandBaseline
    lots: tuple[Lot, ...]
    arrivals: tuple[Arrival, ...]
    projection: ProjectionResult | None
    gap: int
    blockers: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]


def _check_horizon(horizon: int) -> None:
    if not MIN_HORIZON_DAYS <= horizon <= MAX_HORIZON_DAYS:
        raise ValueError(f"horizon_days must be within {MIN_HORIZON_DAYS}..{MAX_HORIZON_DAYS}")


def _analyse_recipient(
    as_of: date,
    facility: FacilityInfo,
    medicine: MedicineInfo,
    data: PairData,
    horizon: int,
    policy: Policy,
) -> _Recipient:
    quantities = quantity_breakdown(data.batches, as_of)
    demand = compute_demand_baseline(data.consumption, as_of, policy)
    classified = classify_inbound(data.inbound, as_of)  # Q9: only confirmed inbound is counted
    arrivals = inbound_arrivals(classified)
    lots = usable_lots(data.batches, as_of)
    adc = demand.adjusted_adc

    warnings: list[DomainWarning] = list(demand.warnings)
    if any(ReasonCode.INBOUND_OVERDUE in c.reason_codes for c in classified):
        warnings.append(
            DomainWarning(
                ReasonCode.INBOUND_OVERDUE,
                "Confirmed inbound past its expected arrival date was not counted (Q12).",
            )
        )

    projection: ProjectionResult | None = None
    gap = 0
    blockers: list[ReasonCode] = []
    if not medicine.presentation_verified or adc is None:  # M4 / R2
        blockers.append(ReasonCode.DATA_INSUFFICIENT)
    else:
        projection = project_inventory(
            as_of=as_of, horizon_days=horizon, lots=lots, arrivals=arrivals, daily_demand=adc
        )
        gap = ceil_units(projection.total_unmet)
        if gap == 0:
            blockers.append(ReasonCode.NO_RECIPIENT_GAP)
    return _Recipient(
        info=facility,
        medicine=medicine,
        as_of=as_of,
        horizon=horizon,
        policy=policy,
        quantities=quantities,
        demand=demand,
        lots=lots,
        arrivals=arrivals,
        projection=projection,
        gap=gap,
        blockers=tuple(blockers),
        warnings=tuple(warnings),
    )


def _summary(r: _Recipient) -> RecipientSummary:
    return RecipientSummary(
        facility=r.info,
        usable_available_quantity=r.quantities.usable_available_quantity,
        adjusted_adc=r.demand.adjusted_adc,
        projected_stockout_date=r.projection.stockout_date if r.projection else None,
        recipient_gap=r.gap,
        horizon_days=r.horizon,
        data_quality_status=r.demand.data_quality_status,
    )


# ---------------------------------------------------------------------------
# Donor evaluation (R4-R6)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Alloc:
    batch: BatchState
    absorbable: int
    take: int


def _allocate(
    recipient: _Recipient,
    adc: Decimal,
    eligible: Sequence[BatchState],
    arrival: date,
    need: int,
    surplus: int,
) -> list[_Alloc]:
    """R4.9 FEFO allocation; absorbable units come from the recipient projection."""
    buffer_days = timedelta(days=recipient.policy.receiving_buffer_days)
    placed: list[Arrival] = []
    remaining_need = need
    remaining_surplus = surplus
    result: list[_Alloc] = []
    for batch in sorted(eligible, key=lambda b: (b.expires_on or date.max, b.batch_id)):
        assert batch.expires_on is not None  # noqa: S101 - eligibility guarantees a known expiry
        cutoff = batch.expires_on - buffer_days
        key = f"candidate:{batch.batch_id}"
        probe = Arrival(arrival, Lot(key, batch.available, batch.expires_on))
        projection = project_inventory(
            as_of=recipient.as_of,
            horizon_days=(cutoff - recipient.as_of).days,  # consumption in [A, cutoff)
            lots=recipient.lots,
            arrivals=(*recipient.arrivals, *placed, probe),
            daily_demand=adc,
        )
        outcome = next(o for o in projection.lots if o.lot_key == key)
        absorbable = floor_units(outcome.consumed)
        take = max(0, min(remaining_need, batch.available, absorbable, remaining_surplus))
        result.append(_Alloc(batch, absorbable, take))
        if take > 0:
            placed.append(Arrival(arrival, Lot(key, take, batch.expires_on)))
            remaining_need -= take
            remaining_surplus -= take
    return result


def _truncate(allocs: Sequence[_Alloc], q: int) -> dict[str, int]:
    """FEFO allocation capped at q units, as {batch_id: quantity}."""
    left = q
    taken: dict[str, int] = {}
    for a in allocs:
        quantity = min(a.take, left)
        if quantity > 0:
            taken[a.batch.batch_id] = quantity
            left -= quantity
    return taken


def _donor_projection(
    as_of: date,
    lots: Sequence[Lot],
    arrivals: Sequence[Arrival],
    adc: Decimal,
    horizon: int,
    removed: dict[str, int],
) -> ProjectionResult:
    reduced = tuple(
        Lot(lot.lot_key, lot.units - removed.get(lot.lot_key, 0), lot.expires_on) for lot in lots
    )
    return project_inventory(
        as_of=as_of, horizon_days=horizon, lots=reduced, arrivals=arrivals, daily_demand=adc
    )


def _donor_safety(
    recipient: _Recipient,
    data: PairData,
    adc: Decimal,
    window: int,
    allocs: Sequence[_Alloc],
    q0: int,
) -> tuple[int, int]:
    """R4.10: largest q <= q0 whose donor unmet over `window` days is not worse than baseline.

    Returns (q, units_rescued_from_expiry). Monotonic in q, so binary search.
    """
    as_of = recipient.as_of
    lots = usable_lots(data.batches, as_of)
    arrivals = inbound_arrivals(classify_inbound(data.inbound, as_of))
    horizon = max(recipient.horizon, window)
    base = _donor_projection(as_of, lots, arrivals, adc, horizon, {})
    base_unmet = sum((d.unmet for d in base.days[:window]), _ZERO)

    def run(q: int) -> ProjectionResult:
        return _donor_projection(as_of, lots, arrivals, adc, horizon, _truncate(allocs, q))

    def passes(q: int) -> bool:
        after = run(q)
        return sum((d.unmet for d in after.days[:window]), _ZERO) <= base_unmet + _TOL

    if passes(q0):
        q = q0
    else:
        lo, hi = 0, q0  # lo passes (nothing removed), hi fails
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if passes(mid):
                lo = mid
            else:
                hi = mid
        q = lo
    rescued = 0
    if q > 0:
        residual_after = run(q).total_expired_residual
        rescued = max(0, floor_units(base.total_expired_residual - residual_after))
    return q, rescued


def _evaluate(
    recipient: _Recipient, donor: DonorInput, only_batch_id: str | None = None
) -> DonorCandidate:
    """R4 checks 1-11 for one donor; every failing code is listed."""
    policy = recipient.policy
    as_of = recipient.as_of
    horizon_end = as_of + timedelta(days=recipient.horizon)
    facility, route, data = donor.facility, donor.route, donor.data
    codes: list[ReasonCode] = []
    warnings: list[DomainWarning] = []

    def add(code: ReasonCode) -> None:
        if code not in codes:
            codes.append(code)

    if facility.status is not FacilityStatus.ACTIVE:  # 1
        add(ReasonCode.DONOR_CLOSED_OR_INACTIVE)
    if route is None:  # 2
        add(ReasonCode.NO_TRANSPORT_ROUTE)
    elif route.status is RouteStatus.UNAVAILABLE:
        add(ReasonCode.TRANSPORT_ROUTE_UNAVAILABLE)
    demand = compute_demand_baseline(data.consumption, as_of, policy)
    adc = demand.adjusted_adc
    if adc is None:  # 3
        add(ReasonCode.DATA_INSUFFICIENT)
    if (  # 4
        recipient.medicine.storage_requirement is StorageRequirement.COLD_CHAIN
        and (
            not recipient.info.has_cold_chain_storage
            or (route is not None and not route.cold_chain_capable)
        )
    ):
        add(ReasonCode.STORAGE_REQUIREMENT_UNSUPPORTED)
    arrival = (  # 5
        as_of + timedelta(days=policy.dispatch_handling_days + route.transit_days)
        if route is not None
        else None
    )

    # Q4 / Q6 / Q7 (reservations are subtracted once, inside Q4; donor inbound is not counted)
    before = quantity_breakdown(data.batches, as_of).usable_available_quantity
    option = select_supplier_option(data.supplier_options, as_of)
    if option is None:
        lead_time = policy.unknown_lead_time_days
        warnings.append(
            DomainWarning(
                ReasonCode.LEAD_TIME_UNKNOWN,
                "No active supplier lead time for the donor; the policy fallback sets its "
                "protected quantity (Q6).",
            )
        )
    else:
        lead_time = option.lead_time_days
    window = lead_time + policy.safety_buffer_days
    protected = ceil_units(adc * window) if adc is not None else None
    surplus = max(0, before - protected) if protected is not None else 0
    if protected is not None and surplus == 0:  # 6
        add(ReasonCode.DONOR_PROTECTED_STOCK_BREACH)

    eligible: list[BatchState] = []
    addressable = 0
    if arrival is not None:
        # 7: B4-eligible batches (cold chain was handled at candidate level in check 4)
        usable = [
            b for b in data.batches if is_usable(b, as_of) and only_batch_id in (None, b.batch_id)
        ]
        earliest_ok = arrival + timedelta(days=policy.receiving_buffer_days)
        eligible = [
            b
            for b in usable
            if b.available > 0 and b.expires_on is not None and b.expires_on > earliest_ok
        ]
        if not eligible:
            if usable and all(b.available == 0 for b in usable):
                add(ReasonCode.STOCK_ALREADY_RESERVED)
            elif usable and all(
                b.expires_on is None or b.expires_on <= earliest_ok for b in usable
            ):
                add(ReasonCode.BATCH_EXPIRES_BEFORE_ARRIVAL)
            else:
                add(ReasonCode.NO_ELIGIBLE_BATCH)
        # 8
        if arrival >= horizon_end:
            add(ReasonCode.TRANSPORT_EXCEEDS_SHORTAGE_WINDOW)
        elif recipient.projection is not None:
            addressable = ceil_units(
                sum((d.unmet for d in recipient.projection.days if d.day >= arrival), _ZERO)
            )

    # 9: FEFO allocation (also run for otherwise-rejected donors so every failing code shows)
    allocs: list[_Alloc] = []
    q0 = 0
    if (
        arrival is not None
        and arrival < horizon_end
        and eligible
        and recipient.demand.adjusted_adc is not None
    ):
        allocs = _allocate(
            recipient, recipient.demand.adjusted_adc, eligible, arrival, addressable, surplus
        )
        q0 = sum(a.take for a in allocs)
        if all(a.absorbable == 0 for a in allocs):
            add(ReasonCode.RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY)

    # 10: donor post-transfer safety (only meaningful for an otherwise acceptable donor)
    q = 0
    rescued = 0
    if not codes and q0 > 0 and adc is not None:
        q, rescued = _donor_safety(recipient, data, adc, window, allocs, q0)
        if q == 0:
            add(ReasonCode.DONOR_PROTECTED_STOCK_BREACH)
    # 11
    if not codes and q == 0:
        add(ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY)

    if codes:  # rejected: nothing is proposed
        rows = tuple(
            BatchAllocation(
                a.batch.batch_id,
                a.batch.batch_number,
                a.batch.expires_on,  # type: ignore[arg-type]
                a.batch.available,
                a.absorbable,
                0,
            )
            for a in allocs
        )
        return DonorCandidate(
            donor=facility,
            status=CandidateStatus.REJECTED,
            is_preventive=False,
            transfer_quantity=0,
            route=route,
            estimated_transport_days=route.transit_days if route else None,
            estimated_arrival_date=arrival,
            batches=rows,
            donor_usable_available_before=before,
            donor_protected_quantity=protected,
            donor_surplus=surplus,
            donor_usable_available_after=before,
            units_rescued_from_expiry=0,
            reason_codes=tuple(codes),
            warnings=tuple(warnings),
        )

    assert arrival is not None and route is not None  # noqa: S101 - feasible needs a route
    taken = _truncate(allocs, q)
    rows = tuple(
        BatchAllocation(
            a.batch.batch_id,
            a.batch.batch_number,
            a.batch.expires_on,  # type: ignore[arg-type]
            a.batch.available,
            a.absorbable,
            taken[a.batch.batch_id],
        )
        for a in allocs
        if a.batch.batch_id in taken
    )
    stockout = recipient.projection.stockout_date if recipient.projection else None
    is_preventive = stockout is None or arrival <= stockout  # R5
    feasible_codes: list[ReasonCode] = []
    if q < addressable:
        feasible_codes.append(ReasonCode.PARTIAL_COVERAGE)
    if not is_preventive:
        warnings.append(
            DomainWarning(
                ReasonCode.TRANSPORT_EXCEEDS_SHORTAGE_WINDOW,
                "The transfer would arrive after the projected stockout; it reduces the "
                "remaining shortage but does not prevent the stockout.",
            )
        )
    return DonorCandidate(
        donor=facility,
        status=CandidateStatus.FEASIBLE,
        is_preventive=is_preventive,
        transfer_quantity=q,
        route=route,
        estimated_transport_days=route.transit_days,
        estimated_arrival_date=arrival,
        batches=rows,
        donor_usable_available_before=before,
        donor_protected_quantity=protected,
        donor_surplus=surplus,
        donor_usable_available_after=before - q,
        units_rescued_from_expiry=rescued,
        reason_codes=tuple(feasible_codes),
        warnings=tuple(warnings),
    )


def _rank_key(c: DonorCandidate) -> tuple[int, int, int, date, int, str]:
    """R7: feasible first (preventive, larger quantity, earlier arrival, more rescued, code)."""
    if c.status is CandidateStatus.FEASIBLE:
        return (
            0,
            0 if c.is_preventive else 1,
            -c.transfer_quantity,
            c.estimated_arrival_date or date.max,
            -c.units_rescued_from_expiry,
            c.donor.code,
        )
    return (1, 0, 0, date.max, 0, c.donor.code)


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------


def find_redistribution_options(
    *,
    as_of: date,
    recipient: FacilityInfo,
    recipient_data: PairData,
    medicine: MedicineInfo,
    donors: Sequence[DonorInput],
    policy: Policy,
    horizon_days: int | None = None,
) -> RedistributionResult:
    """R1-R7: ranked donor candidates for one recipient and medicine.

    `donors` must already be the R3 universe (every other facility holding a batch of the
    medicine in any status); this function does not look at donors with nothing on hand.
    """
    horizon = horizon_days if horizon_days is not None else policy.redistribution_horizon_days
    _check_horizon(horizon)
    ctx = _analyse_recipient(as_of, recipient, medicine, recipient_data, horizon, policy)
    reasons: list[ReasonCode] = [*ctx.demand.reason_codes, *ctx.blockers]
    candidates: tuple[DonorCandidate, ...] = ()
    if not ctx.blockers:
        evaluated = [
            _evaluate(ctx, d) for d in donors if d.facility.facility_id != recipient.facility_id
        ]
        candidates = tuple(sorted(evaluated, key=_rank_key))
    return RedistributionResult(
        as_of=as_of,
        recipient=_summary(ctx),
        candidates=candidates,
        reason_codes=tuple(dict.fromkeys(reasons)),
        warnings=ctx.warnings,
    )


def find_recipient_options(
    *,
    as_of: date,
    donor: FacilityInfo,
    donor_data: PairData,
    batch_id: str,
    medicine: MedicineInfo,
    recipients: Sequence[RecipientInput],
    policy: Policy,
    horizon_days: int | None = None,
) -> RecipientOptionsResult:
    """R8: evaluate each other facility as recipient of one single donor batch (R1-R5)."""
    horizon = horizon_days if horizon_days is not None else policy.redistribution_horizon_days
    _check_horizon(horizon)
    rows: list[RecipientCandidate] = []
    warnings: list[DomainWarning] = []
    for candidate in recipients:
        if candidate.facility.facility_id == donor.facility_id:
            continue
        ctx = _analyse_recipient(
            as_of, candidate.facility, medicine, candidate.data, horizon, policy
        )
        warnings.extend(ctx.warnings)
        if ctx.blockers:
            rows.append(
                RecipientCandidate(
                    recipient=candidate.facility,
                    status=CandidateStatus.REJECTED,
                    is_preventive=False,
                    transfer_quantity=0,
                    estimated_arrival_date=None,
                    absorbable_units=0,
                    recipient_gap=ctx.gap,
                    reason_codes=ctx.blockers,
                    warnings=(),
                )
            )
            continue
        result = _evaluate(
            ctx, DonorInput(donor, candidate.route, donor_data), only_batch_id=batch_id
        )
        rows.append(
            RecipientCandidate(
                recipient=candidate.facility,
                status=result.status,
                is_preventive=result.is_preventive,
                transfer_quantity=result.transfer_quantity,
                estimated_arrival_date=result.estimated_arrival_date,
                absorbable_units=sum(b.absorbable_units for b in result.batches),
                recipient_gap=ctx.gap,
                reason_codes=result.reason_codes,
                warnings=result.warnings,
            )
        )

    def key(r: RecipientCandidate) -> tuple[int, int, int, date, str]:
        if r.status is CandidateStatus.FEASIBLE:
            return (
                0,
                0 if r.is_preventive else 1,
                -r.transfer_quantity,
                r.estimated_arrival_date or date.max,
                r.recipient.code,
            )
        return (1, 0, 0, date.max, r.recipient.code)

    unique = {w.code: w for w in warnings}
    return RecipientOptionsResult(
        as_of=as_of,
        batch_id=batch_id,
        candidates=tuple(sorted(rows, key=key)),
        warnings=tuple(unique.values()),
    )
