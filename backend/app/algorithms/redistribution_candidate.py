"""Donor compatibility checks, batch allocation and candidate ranking."""

from __future__ import annotations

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
)
from app.algorithms.redistribution_units import ceil_units
from app.algorithms.types import DomainWarning

_ZERO = Decimal(0)


def evaluate_candidate(
    recipient: RecipientContext,
    donor: DonorInput,
    only_batch_id: str | None = None,
) -> DonorCandidate:
    policy = recipient.policy
    as_of = recipient.as_of
    horizon_end = as_of + timedelta(days=recipient.horizon)
    facility, route, data = donor.facility, donor.route, donor.data
    codes: list[ReasonCode] = []
    warnings: list[DomainWarning] = []

    def add(code: ReasonCode) -> None:
        if code not in codes:
            codes.append(code)

    if facility.status is not FacilityStatus.ACTIVE:
        add(ReasonCode.DONOR_CLOSED_OR_INACTIVE)
    if route is None:
        add(ReasonCode.NO_TRANSPORT_ROUTE)
    elif route.status is RouteStatus.UNAVAILABLE:
        add(ReasonCode.TRANSPORT_ROUTE_UNAVAILABLE)
    demand_baseline = compute_demand_baseline(data.consumption, as_of, policy)
    adc = demand_baseline.adjusted_adc
    if adc is None:
        add(ReasonCode.DATA_INSUFFICIENT)
    if recipient.medicine.storage_requirement is StorageRequirement.COLD_CHAIN and (
        not recipient.info.has_cold_chain_storage
        or (route is not None and not route.cold_chain_capable)
    ):
        add(ReasonCode.STORAGE_REQUIREMENT_UNSUPPORTED)
    arrival = (
        as_of + timedelta(days=policy.dispatch_handling_days + route.transit_days)
        if route is not None
        else None
    )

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
    if protected is not None and surplus == 0:
        add(ReasonCode.DONOR_PROTECTED_STOCK_BREACH)

    eligible: list[EligibleBatch] = []
    addressable = 0
    if arrival is not None:
        usable = [
            batch
            for batch in data.batches
            if is_usable(batch, as_of) and only_batch_id in (None, batch.batch_id)
        ]
        earliest_ok = arrival + timedelta(days=policy.receiving_buffer_days)
        for batch in usable:
            expires_on = batch.expires_on
            if batch.available > 0 and expires_on is not None and expires_on > earliest_ok:
                eligible.append(EligibleBatch(batch, expires_on))
        if not eligible:
            if usable and all(batch.available == 0 for batch in usable):
                add(ReasonCode.STOCK_ALREADY_RESERVED)
            elif usable and all(
                batch.expires_on is None or batch.expires_on <= earliest_ok for batch in usable
            ):
                add(ReasonCode.BATCH_EXPIRES_BEFORE_ARRIVAL)
            else:
                add(ReasonCode.NO_ELIGIBLE_BATCH)
        if arrival >= horizon_end:
            add(ReasonCode.TRANSPORT_EXCEEDS_SHORTAGE_WINDOW)
        elif recipient.projection is not None:
            addressable = ceil_units(
                sum(
                    (day.unmet for day in recipient.projection.days if day.day >= arrival),
                    _ZERO,
                )
            )

    allocations: list[Allocation] = []
    q0 = 0
    if (
        arrival is not None
        and arrival < horizon_end
        and eligible
        and recipient.demand.adjusted_adc is not None
    ):
        allocations = allocate(
            recipient,
            recipient.demand.adjusted_adc,
            eligible,
            arrival,
            addressable,
            surplus,
        )
        q0 = sum(allocation.take for allocation in allocations)
        if all(allocation.absorbable == 0 for allocation in allocations):
            add(ReasonCode.RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY)

    quantity = 0
    rescued = 0
    if not codes and q0 > 0 and adc is not None:
        quantity, rescued = donor_safety(
            recipient,
            data,
            adc,
            window,
            allocations,
            q0,
        )
        if quantity == 0:
            add(ReasonCode.DONOR_PROTECTED_STOCK_BREACH)
    if not codes and quantity == 0:
        add(ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY)

    if codes:
        rows = tuple(
            BatchAllocation(
                allocation.batch.batch_id,
                allocation.batch.batch_number,
                allocation.expires_on,
                allocation.batch.available,
                allocation.absorbable,
                0,
            )
            for allocation in allocations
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

    if arrival is None or route is None:
        raise AssertionError("feasible donor candidate requires an arrival and route")
    taken = truncate(allocations, quantity)
    rows = tuple(
        BatchAllocation(
            allocation.batch.batch_id,
            allocation.batch.batch_number,
            allocation.expires_on,
            allocation.batch.available,
            allocation.absorbable,
            taken[allocation.batch.batch_id],
        )
        for allocation in allocations
        if allocation.batch.batch_id in taken
    )
    stockout = recipient.projection.stockout_date if recipient.projection else None
    is_preventive = stockout is None or arrival <= stockout
    feasible_codes: list[ReasonCode] = []
    if quantity < addressable:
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
        transfer_quantity=quantity,
        route=route,
        estimated_transport_days=route.transit_days,
        estimated_arrival_date=arrival,
        batches=rows,
        donor_usable_available_before=before,
        donor_protected_quantity=protected,
        donor_surplus=surplus,
        donor_usable_available_after=before - quantity,
        units_rescued_from_expiry=rescued,
        reason_codes=tuple(feasible_codes),
        warnings=tuple(warnings),
    )


def candidate_rank_key(candidate: DonorCandidate) -> tuple[int, int, int, date, int, str]:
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
