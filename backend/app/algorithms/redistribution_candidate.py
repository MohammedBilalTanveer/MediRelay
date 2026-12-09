"""Donor compatibility checks, batch allocation and candidate ranking (DOMAIN_RULES §10, R4).

`evaluate_candidate` runs the R4 checks as a fixed sequence of named stages. The order in which
reason codes are recorded is part of the API output, so the stages run in this order:

1. donor/route/demand/storage compatibility;
2. donor protected stock (Q6/Q7);
3. batch eligibility at arrival plus the receiving buffer (B4) and the shortage window;
4. FEFO allocation against what the recipient can absorb before expiry;
5. donor post-transfer safety (R4.10).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.algorithms.demand import compute_demand_baseline
from app.algorithms.enums import (
    CandidateStatus,
    FacilityStatus,
    ReasonCode,
    RouteStatus,
    StorageRequirement,
)
from app.algorithms.forecasting import select_supplier_option
from app.algorithms.inventory import is_usable, quantity_breakdown
from app.algorithms.redistribution_allocation import (
    Allocation,
    EligibleBatch,
    allocate,
    truncate,
)
from app.algorithms.redistribution_donor_safety import donor_safety
from app.algorithms.redistribution_recipient import RecipientContext
from app.algorithms.redistribution_types import (
    BatchAllocation,
    DonorCandidate,
    DonorInput,
    PairData,
    RouteInfo,
)
from app.algorithms.redistribution_units import ceil_units
from app.algorithms.types import DomainWarning

_ZERO = Decimal(0)

_LEAD_TIME_UNKNOWN_WARNING = DomainWarning(
    ReasonCode.LEAD_TIME_UNKNOWN,
    "No active supplier lead time for the donor; the policy fallback sets its "
    "protected quantity (Q6).",
)
_ARRIVES_AFTER_STOCKOUT_WARNING = DomainWarning(
    ReasonCode.TRANSPORT_EXCEEDS_SHORTAGE_WINDOW,
    "The transfer would arrive after the projected stockout; it reduces the "
    "remaining shortage but does not prevent the stockout.",
)


class _ReasonCodes:
    """Ordered, de-duplicated reason codes (first occurrence wins)."""

    def __init__(self, initial: Sequence[ReasonCode] = ()) -> None:
        self._codes: list[ReasonCode] = list(dict.fromkeys(initial))

    def add(self, code: ReasonCode | None) -> None:
        if code is not None and code not in self._codes:
            self._codes.append(code)

    def __bool__(self) -> bool:
        return bool(self._codes)

    def as_tuple(self) -> tuple[ReasonCode, ...]:
        return tuple(self._codes)


@dataclass(frozen=True, slots=True)
class _DonorProtection:
    """Donor stock before the transfer and the quantity it must keep (Q6/Q7)."""

    usable_before: int
    window_days: int
    protected: int | None  # None when the donor's demand is unknown
    surplus: int
    warnings: tuple[DomainWarning, ...]


@dataclass(frozen=True, slots=True)
class _BatchEligibility:
    eligible: tuple[EligibleBatch, ...]
    blocker: ReasonCode | None


def _compatibility_codes(
    recipient: RecipientContext, donor: DonorInput, donor_adc: Decimal | None
) -> tuple[ReasonCode, ...]:
    """Facility status, route availability, donor demand data and cold-chain support."""
    codes: list[ReasonCode] = []
    if donor.facility.status is not FacilityStatus.ACTIVE:
        codes.append(ReasonCode.DONOR_CLOSED_OR_INACTIVE)
    if donor.route is None:
        codes.append(ReasonCode.NO_TRANSPORT_ROUTE)
    elif donor.route.status is RouteStatus.UNAVAILABLE:
        codes.append(ReasonCode.TRANSPORT_ROUTE_UNAVAILABLE)
    if donor_adc is None:
        codes.append(ReasonCode.DATA_INSUFFICIENT)
    if recipient.medicine.storage_requirement is StorageRequirement.COLD_CHAIN and (
        not recipient.info.has_cold_chain_storage
        or (donor.route is not None and not donor.route.cold_chain_capable)
    ):
        codes.append(ReasonCode.STORAGE_REQUIREMENT_UNSUPPORTED)
    return tuple(codes)


def _donor_protection(
    recipient: RecipientContext, data: PairData, donor_adc: Decimal | None
) -> _DonorProtection:
    """Protected quantity = ceil(donor ADC x (lead time + safety buffer)); surplus is the rest."""
    policy = recipient.policy
    usable_before = quantity_breakdown(data.batches, recipient.as_of).usable_available_quantity
    option = select_supplier_option(data.supplier_options, recipient.as_of)
    lead_time = policy.unknown_lead_time_days if option is None else option.lead_time_days
    warnings = (_LEAD_TIME_UNKNOWN_WARNING,) if option is None else ()
    window_days = lead_time + policy.safety_buffer_days
    protected = ceil_units(donor_adc * window_days) if donor_adc is not None else None
    surplus = max(0, usable_before - protected) if protected is not None else 0
    return _DonorProtection(usable_before, window_days, protected, surplus, warnings)


def _arrival_date(recipient: RecipientContext, route: RouteInfo | None) -> date | None:
    if route is None:
        return None
    handling = recipient.policy.dispatch_handling_days
    return recipient.as_of + timedelta(days=handling + route.transit_days)


def _batch_eligibility(
    recipient: RecipientContext, data: PairData, arrival: date, only_batch_id: str | None
) -> _BatchEligibility:
    """B1/B5 usable batches that still have stock and outlive arrival + receiving buffer (B4)."""
    as_of = recipient.as_of
    usable = [
        batch
        for batch in data.batches
        if is_usable(batch, as_of) and only_batch_id in (None, batch.batch_id)
    ]
    earliest_ok = arrival + timedelta(days=recipient.policy.receiving_buffer_days)
    eligible = tuple(
        EligibleBatch(batch, batch.expires_on)
        for batch in usable
        if batch.available > 0 and batch.expires_on is not None and batch.expires_on > earliest_ok
    )
    if eligible:
        return _BatchEligibility(eligible, None)
    if usable and all(batch.available == 0 for batch in usable):
        blocker = ReasonCode.STOCK_ALREADY_RESERVED
    elif usable and all(
        batch.expires_on is None or batch.expires_on <= earliest_ok for batch in usable
    ):
        blocker = ReasonCode.BATCH_EXPIRES_BEFORE_ARRIVAL
    else:
        blocker = ReasonCode.NO_ELIGIBLE_BATCH
    return _BatchEligibility((), blocker)


def _addressable_units(recipient: RecipientContext, arrival: date) -> int:
    """Recipient unmet demand from the arrival date to the end of the horizon (R4)."""
    if recipient.projection is None:
        return 0
    return ceil_units(
        sum((day.unmet for day in recipient.projection.days if day.day >= arrival), _ZERO)
    )


def _allocations(
    recipient: RecipientContext,
    arrival: date | None,
    horizon_end: date,
    eligible: Sequence[EligibleBatch],
    addressable: int,
    surplus: int,
) -> list[Allocation]:
    """FEFO allocation (R5); empty when no batch can arrive in time or recipient demand is unknown.

    `allocate` returns one row per eligible batch, so a non-empty result means it ran.
    """
    recipient_adc = recipient.demand.adjusted_adc
    if arrival is None or arrival >= horizon_end or not eligible or recipient_adc is None:
        return []
    return allocate(recipient, recipient_adc, eligible, arrival, addressable, surplus)


def _batch_rows(
    allocations: Sequence[Allocation], taken: dict[str, int] | None
) -> tuple[BatchAllocation, ...]:
    """Rejected candidates list every evaluated batch at 0 units; feasible ones list taken units."""
    return tuple(
        BatchAllocation(
            allocation.batch.batch_id,
            allocation.batch.batch_number,
            allocation.expires_on,
            allocation.batch.available,
            allocation.absorbable,
            0 if taken is None else taken[allocation.batch.batch_id],
        )
        for allocation in allocations
        if taken is None or allocation.batch.batch_id in taken
    )


def evaluate_candidate(
    recipient: RecipientContext,
    donor: DonorInput,
    only_batch_id: str | None = None,
) -> DonorCandidate:
    """Evaluate one donor for the recipient (R4) and return a feasible or rejected candidate."""
    horizon_end = recipient.as_of + timedelta(days=recipient.horizon)
    donor_adc = compute_demand_baseline(
        donor.data.consumption, recipient.as_of, recipient.policy
    ).adjusted_adc
    codes = _ReasonCodes(_compatibility_codes(recipient, donor, donor_adc))

    protection = _donor_protection(recipient, donor.data, donor_adc)
    if protection.protected is not None and protection.surplus == 0:
        codes.add(ReasonCode.DONOR_PROTECTED_STOCK_BREACH)

    arrival = _arrival_date(recipient, donor.route)
    eligible: tuple[EligibleBatch, ...] = ()
    addressable = 0
    if arrival is not None:
        eligibility = _batch_eligibility(recipient, donor.data, arrival, only_batch_id)
        eligible = eligibility.eligible
        codes.add(eligibility.blocker)
        if arrival >= horizon_end:
            codes.add(ReasonCode.TRANSPORT_EXCEEDS_SHORTAGE_WINDOW)
        else:
            addressable = _addressable_units(recipient, arrival)

    allocations = _allocations(
        recipient, arrival, horizon_end, eligible, addressable, protection.surplus
    )
    if allocations and all(allocation.absorbable == 0 for allocation in allocations):
        codes.add(ReasonCode.RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY)
    first_pass_units = sum(allocation.take for allocation in allocations)

    quantity = rescued = 0
    if not codes and first_pass_units > 0 and donor_adc is not None:
        quantity, rescued = donor_safety(
            recipient,
            donor.data,
            donor_adc,
            protection.window_days,
            allocations,
            first_pass_units,
        )
        if quantity == 0:
            codes.add(ReasonCode.DONOR_PROTECTED_STOCK_BREACH)
    if not codes and quantity == 0:
        codes.add(ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY)

    if codes:
        return _rejected_candidate(donor, arrival, allocations, protection, codes.as_tuple())
    if arrival is None or donor.route is None:
        raise AssertionError("feasible donor candidate requires an arrival and route")
    return _feasible_candidate(
        recipient,
        donor,
        donor.route,
        arrival,
        allocations,
        protection,
        quantity=quantity,
        rescued=rescued,
        addressable=addressable,
    )


def _rejected_candidate(
    donor: DonorInput,
    arrival: date | None,
    allocations: Sequence[Allocation],
    protection: _DonorProtection,
    codes: tuple[ReasonCode, ...],
) -> DonorCandidate:
    return DonorCandidate(
        donor=donor.facility,
        status=CandidateStatus.REJECTED,
        is_preventive=False,
        transfer_quantity=0,
        route=donor.route,
        estimated_transport_days=donor.route.transit_days if donor.route else None,
        estimated_arrival_date=arrival,
        batches=_batch_rows(allocations, taken=None),
        donor_usable_available_before=protection.usable_before,
        donor_protected_quantity=protection.protected,
        donor_surplus=protection.surplus,
        donor_usable_available_after=protection.usable_before,
        units_rescued_from_expiry=0,
        reason_codes=codes,
        warnings=protection.warnings,
    )


def _feasible_candidate(
    recipient: RecipientContext,
    donor: DonorInput,
    route: RouteInfo,
    arrival: date,
    allocations: Sequence[Allocation],
    protection: _DonorProtection,
    *,
    quantity: int,
    rescued: int,
    addressable: int,
) -> DonorCandidate:
    stockout = recipient.projection.stockout_date if recipient.projection else None
    is_preventive = stockout is None or arrival <= stockout
    reason_codes = (ReasonCode.PARTIAL_COVERAGE,) if quantity < addressable else ()
    warnings = protection.warnings + (() if is_preventive else (_ARRIVES_AFTER_STOCKOUT_WARNING,))
    return DonorCandidate(
        donor=donor.facility,
        status=CandidateStatus.FEASIBLE,
        is_preventive=is_preventive,
        transfer_quantity=quantity,
        route=route,
        estimated_transport_days=route.transit_days,
        estimated_arrival_date=arrival,
        batches=_batch_rows(allocations, taken=truncate(allocations, quantity)),
        donor_usable_available_before=protection.usable_before,
        donor_protected_quantity=protection.protected,
        donor_surplus=protection.surplus,
        donor_usable_available_after=protection.usable_before - quantity,
        units_rescued_from_expiry=rescued,
        reason_codes=reason_codes,
        warnings=warnings,
    )


def candidate_rank_key(candidate: DonorCandidate) -> tuple[int, int, int, date, int, str]:
    """R7: feasible, preventive, more units, earlier arrival, more rescue, then donor code."""
    if candidate.status is CandidateStatus.FEASIBLE:
        return (
            0,
            0 if candidate.is_preventive else 1,
            -candidate.transfer_quantity,
            candidate.estimated_arrival_date or date.max,
            -candidate.units_rescued_from_expiry,
            candidate.donor.code,
        )
    return (1, 0, 0, date.max, 0, candidate.donor.code)
