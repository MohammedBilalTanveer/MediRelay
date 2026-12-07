"""R1-R8 redistribution engine (hand-calculated expectations).

Common setup: as_of = D = 2026-12-07, Policy() defaults (receiving buffer 7, dispatch handling 1,
safety buffer 7). Every pair has 90 observed days of constant demand so adjusted_adc == the rate.
Donor lead time is 10 days (supplier option) unless stated, so donor window W = 10 + 7 = 17 and
protected = rate * 17. A route of 1 transit day gives arrival A = D + 1 + 1 = D + 2.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.algorithms.enums import (
    BatchStatus,
    CandidateStatus,
    ConsumptionDataStatus,
    DataQualityStatus,
    FacilityStatus,
    InboundSourceType,
    ReasonCode,
    RouteStatus,
    ShipmentStatus,
    StorageRequirement,
    TransferStatus,
)
from app.algorithms.redistribution import (
    DonorCandidate,
    DonorInput,
    FacilityInfo,
    MedicineInfo,
    PairData,
    RecipientInput,
    RedistributionResult,
    RouteInfo,
    find_recipient_options,
    find_redistribution_options,
)
from app.algorithms.types import (
    BatchState,
    ConsumptionRecord,
    InboundEvent,
    Policy,
    SupplierOption,
)

D = date(2026, 12, 7)
R = ReasonCode
POLICY = Policy()
MED = MedicineInfo("med-1", StorageRequirement.ROOM_TEMPERATURE)
COLD = MedicineInfo("med-1", StorageRequirement.COLD_CHAIN)


def day(n: int) -> date:
    return D + timedelta(days=n)


def demand(rate: int, days: int = 90) -> tuple[ConsumptionRecord, ...]:
    return tuple(
        ConsumptionRecord(day(-o), rate, ConsumptionDataStatus.OBSERVED) for o in range(1, days + 1)
    )


def option(lead: int = 10) -> tuple[SupplierOption, ...]:
    return (SupplierOption("sup-1", "SUP-A", True, lead, day(-365)),)


def batch(
    bid: str,
    units: int,
    exp: int,
    *,
    reserved: int = 0,
    status: BatchStatus = BatchStatus.AVAILABLE,
) -> BatchState:
    return BatchState(bid, f"N-{bid}", day(exp), units, reserved, status)


def pair(
    batches: list[BatchState],
    rate: int | None,
    *,
    inbound: list[InboundEvent] | None = None,
    lead: int = 10,
) -> PairData:
    return PairData(
        batches=tuple(batches),
        consumption=demand(rate) if rate is not None else (),
        inbound=tuple(inbound or ()),
        supplier_options=option(lead),
    )


def fac(code: str, *, status: FacilityStatus = FacilityStatus.ACTIVE, cold: bool = True):
    return FacilityInfo(f"fac-{code}", code, status, cold)


def route(transit: int = 1, *, cold: bool = True, status: RouteStatus = RouteStatus.AVAILABLE):
    return RouteInfo(f"route-{transit}", transit, cold, status)


RECIPIENT = fac("REC")


def donor(
    code: str,
    batches: list[BatchState],
    rate: int | None = 1,
    *,
    transit: int | None = 1,
    status: FacilityStatus = FacilityStatus.ACTIVE,
    cold_route: bool = True,
    route_status: RouteStatus = RouteStatus.AVAILABLE,
    lead: int = 10,
) -> DonorInput:
    return DonorInput(
        fac(code, status=status),
        None if transit is None else route(transit, cold=cold_route, status=route_status),
        pair(batches, rate, lead=lead),
    )


def run(
    donors: list[DonorInput],
    *,
    recipient_batches: list[BatchState] | None = None,
    recipient_rate: int | None = 10,
    recipient_inbound: list[InboundEvent] | None = None,
    medicine: MedicineInfo = MED,
    recipient: FacilityInfo = RECIPIENT,
    horizon: int | None = 30,
) -> RedistributionResult:
    return find_redistribution_options(
        as_of=D,
        recipient=recipient,
        recipient_data=pair(recipient_batches or [], recipient_rate, inbound=recipient_inbound),
        medicine=medicine,
        donors=donors,
        policy=POLICY,
        horizon_days=horizon,
    )


def only(result: RedistributionResult) -> DonorCandidate:
    assert len(result.candidates) == 1
    return result.candidates[0]


# --- baseline arithmetic ----------------------------------------------------------------------


def test_recipient_gap_and_feasible_candidate_hand_calculation() -> None:
    # Recipient: 0 usable, rate 10 -> unmet 10/day for 30 days = 300; A = D+2 -> addressable 280.
    # Donor: 200 units, rate 1, protected = 1*17 = 17 -> surplus 183 caps the transfer.
    result = run([donor("DON", [batch("a", 200, 200)])])
    assert result.recipient.recipient_gap == 300
    assert result.recipient.usable_available_quantity == 0
    assert result.recipient.projected_stockout_date == D
    c = only(result)
    assert c.status is CandidateStatus.FEASIBLE
    assert c.estimated_arrival_date == day(2)
    assert c.donor_usable_available_before == 200
    assert c.donor_protected_quantity == 17
    assert c.donor_surplus == 183
    assert c.transfer_quantity == 183  # min(addressable 280, batch 200, absorbable, surplus 183)
    assert c.donor_usable_available_after == 17 >= c.donor_protected_quantity
    assert not c.is_preventive  # arrives D+2, stockout was D
    assert R.PARTIAL_COVERAGE in c.reason_codes
    assert [w.code for w in c.warnings] == [R.TRANSPORT_EXCEEDS_SHORTAGE_WINDOW]


def test_transfer_never_exceeds_gap_batch_or_surplus() -> None:
    # Gap-limited: recipient rate 1 -> addressable 28 < surplus.
    gap_limited = only(run([donor("D1", [batch("a", 200, 200)])], recipient_rate=1))
    assert gap_limited.transfer_quantity == 28
    assert R.PARTIAL_COVERAGE not in gap_limited.reason_codes
    # Batch-limited: batch holds 50, surplus is 133 on a 150 unit donor? use 50 only.
    batch_limited = only(run([donor("D2", [batch("a", 50, 200)])]))
    assert batch_limited.transfer_quantity == 33  # surplus = 50 - 17
    # Large donor, small batch available: 120 across two batches of 60 -> still <= surplus 103.
    two = only(run([donor("D3", [batch("a", 60, 100), batch("b", 60, 200)])]))
    assert two.transfer_quantity == 103
    assert sum(b.quantity for b in two.batches) == 103
    for b in two.batches:
        assert b.quantity <= b.available_quantity


def test_reservations_reduce_available_once_and_protected_is_independent() -> None:
    # 200 on hand, 50 reserved: available 150; protected stays 17 -> surplus 133.
    c = only(run([donor("DON", [batch("a", 200, 200, reserved=50)])]))
    assert c.donor_usable_available_before == 150
    assert c.donor_protected_quantity == 17
    assert c.donor_surplus == 133
    assert c.transfer_quantity == 133
    assert c.donor_usable_available_after == 17
    assert c.batches[0].available_quantity == 150


def test_fully_reserved_donor_is_rejected_with_stock_already_reserved() -> None:
    c = only(run([donor("DON", [batch("a", 100, 200, reserved=100)])]))
    assert c.status is CandidateStatus.REJECTED
    assert R.STOCK_ALREADY_RESERVED in c.reason_codes
    assert R.DONOR_PROTECTED_STOCK_BREACH in c.reason_codes  # surplus is 0 as well
    assert c.transfer_quantity == 0


# --- batch eligibility ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "status",
    [BatchStatus.RECALLED, BatchStatus.QUARANTINED, BatchStatus.DAMAGED, BatchStatus.BLOCKED],
)
def test_non_available_batches_are_never_transferred(status: BatchStatus) -> None:
    bad = batch("bad", 5000, 200, status=status)
    good = batch("good", 200, 200)
    c = only(run([donor("DON", [bad, good])]))
    assert {b.batch_id for b in c.batches} == {"good"}
    assert c.donor_usable_available_before == 200  # the blocked 5000 never counts


def test_expired_batch_is_never_transferred() -> None:
    expired = batch("old", 5000, -1)
    on_boundary = batch("today", 5000, 0)  # expires_on == D is expired (B1)
    good = batch("good", 200, 200)
    c = only(run([donor("DON", [expired, on_boundary, good])]))
    assert {b.batch_id for b in c.batches} == {"good"}


def test_donor_with_only_ineligible_batches_is_rejected() -> None:
    bad = [
        batch("e", 500, -3),
        batch("r", 500, 200, status=BatchStatus.RECALLED),
        batch("q", 500, 200, status=BatchStatus.QUARANTINED),
        batch("d", 500, 200, status=BatchStatus.DAMAGED),
    ]
    c = only(run([donor("DON", bad)]))
    assert c.status is CandidateStatus.REJECTED
    assert R.NO_ELIGIBLE_BATCH in c.reason_codes
    assert c.transfer_quantity == 0 and c.batches == ()


def test_batch_expiring_before_arrival_plus_buffer_is_rejected() -> None:
    # A = D+2, buffer 7 -> must expire after D+9. Expiry D+9 fails, D+10 passes.
    early = only(run([donor("E", [batch("a", 200, 9)])]))
    assert R.BATCH_EXPIRES_BEFORE_ARRIVAL in early.reason_codes
    ok = only(run([donor("E", [batch("a", 200, 10)])]))
    assert ok.status is CandidateStatus.FEASIBLE


# --- FEFO / absorbable ------------------------------------------------------------------------


def test_fefo_allocation_does_not_double_count_recipient_demand() -> None:
    # Batch a expires D+12: cutoff D+5, recipient consumes D+2..D+4 = 3 days * 10 = 30.
    # Batch b expires D+300 absorbs the rest. Total never exceeds the addressable 280.
    c = only(run([donor("DON", [batch("a", 500, 12), batch("b", 500, 300)], rate=1)]))
    by_id = {b.batch_id: b for b in c.batches}
    assert by_id["a"].absorbable_units == 30 and by_id["a"].quantity == 30
    assert by_id["b"].quantity == 250
    assert c.transfer_quantity == 280  # == addressable gap (D+2..D+29 at 10/day), not 300+
    assert c.donor_usable_available_after == 1000 - 280


def test_recipient_must_consume_before_expiry_else_rejected() -> None:
    # Recipient's own older lot (expires D+11) is consumed first (FEFO) through D+5; the offered
    # batch (D+12, cutoff D+5) therefore absorbs nothing before its buffer.
    own = [batch("own", 60, 11)]
    c = only(run([donor("DON", [batch("a", 500, 12)])], recipient_batches=own))
    assert c.status is CandidateStatus.REJECTED
    assert R.RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY in c.reason_codes
    assert c.batches[0].absorbable_units == 0 and c.batches[0].quantity == 0
    assert c.transfer_quantity == 0


# --- inbound: only confirmed counts -----------------------------------------------------------


def _shipment(status: ShipmentStatus, qty: int, arrival: int) -> InboundEvent:
    return InboundEvent(
        source_type=InboundSourceType.SUPPLIER_SHIPMENT,
        source_id=f"s-{status.value}",
        reference_code=f"SHP-{status.value}",
        quantity=qty,
        expected_arrival_date=day(arrival),
        shipment_status=status,
    )


def _transfer_in(status: TransferStatus, qty: int, arrival: int) -> InboundEvent:
    return InboundEvent(
        source_type=InboundSourceType.TRANSFER,
        source_id=f"t-{status.value}",
        reference_code=f"TRF-{status.value}",
        quantity=qty,
        expected_arrival_date=day(arrival),
        transfer_status=status,
        expires_on=day(200),
        lot_key=f"b-{status.value}",
    )


def test_proposed_and_conditional_inbound_are_not_confirmed_supply() -> None:
    not_counted = [
        _shipment(ShipmentStatus.PLANNED, 5000, 1),
        _transfer_in(TransferStatus.APPROVED, 5000, 1),
        _transfer_in(TransferStatus.PROPOSED, 5000, 1),
        _shipment(ShipmentStatus.CONFIRMED, 5000, -2),  # overdue
    ]
    base = run([donor("DON", [batch("a", 200, 200)])])
    with_inbound = run([donor("DON", [batch("a", 200, 200)])], recipient_inbound=not_counted)
    assert with_inbound.recipient.recipient_gap == base.recipient.recipient_gap == 300
    assert [w.code for w in with_inbound.warnings] == [R.INBOUND_OVERDUE]


def test_confirmed_and_in_transit_inbound_closes_the_gap() -> None:
    confirmed = run(
        [donor("DON", [batch("a", 200, 200)])],
        recipient_inbound=[_shipment(ShipmentStatus.DELAYED, 300, 0)],
    )
    assert confirmed.recipient.recipient_gap == 0
    assert confirmed.candidates == ()
    assert R.NO_RECIPIENT_GAP in confirmed.reason_codes
    in_transit = run(
        [donor("DON", [batch("a", 200, 200)])],
        recipient_inbound=[_transfer_in(TransferStatus.DISPATCHED_SIMULATED, 100, 3)],
    )
    # 100 arrive D+3: 3 days unmet (30), then 100 units cover 10 days -> 300 - 100 unmet.
    assert in_transit.recipient.recipient_gap == 300 - 100


# --- unknown / zero / limited data ------------------------------------------------------------


def test_unknown_recipient_demand_gives_no_candidates_and_no_fake_stockout() -> None:
    result = run([donor("DON", [batch("a", 200, 200)])], recipient_rate=None)
    assert result.candidates == ()
    assert result.recipient.adjusted_adc is None
    assert result.recipient.projected_stockout_date is None
    assert result.recipient.recipient_gap == 0
    assert result.recipient.data_quality_status is DataQualityStatus.INSUFFICIENT
    assert R.DATA_INSUFFICIENT in result.reason_codes
    assert R.INSUFFICIENT_DEMAND_HISTORY in result.reason_codes


def test_zero_recipient_demand_is_not_a_division_error() -> None:
    result = run([donor("DON", [batch("a", 200, 200)])], recipient_rate=0)
    assert result.recipient.recipient_gap == 0
    assert result.recipient.projected_stockout_date is None
    assert result.candidates == ()
    assert (
        R.NO_RECIPIENT_GAP in result.reason_codes and R.ZERO_OBSERVED_DEMAND in result.reason_codes
    )


def test_zero_stock_recipient_with_demand_has_gap() -> None:
    result = run([], recipient_batches=[], recipient_rate=10)
    assert result.recipient.usable_available_quantity == 0
    assert result.recipient.recipient_gap == 300
    assert result.candidates == ()  # no donors given


def test_donor_with_unknown_demand_is_rejected_not_estimated() -> None:
    c = only(run([donor("DON", [batch("a", 200, 200)], rate=None)]))
    assert c.status is CandidateStatus.REJECTED
    assert c.reason_codes == (R.DATA_INSUFFICIENT,)
    assert c.donor_protected_quantity is None and c.donor_surplus == 0


def test_donor_with_zero_demand_has_no_protected_stock() -> None:
    c = only(run([donor("DON", [batch("a", 200, 200)], rate=0)]))
    assert c.donor_protected_quantity == 0
    assert c.donor_surplus == 200
    assert c.transfer_quantity == 200


def test_limited_history_is_reported_as_limited_not_sufficient() -> None:
    short = tuple(
        ConsumptionRecord(day(-o), 10, ConsumptionDataStatus.OBSERVED) for o in range(1, 11)
    )  # 10 observed days: 7-day window ok, 30-day window under its minimum of 20
    result = find_redistribution_options(
        as_of=D,
        recipient=RECIPIENT,
        recipient_data=PairData(consumption=short, supplier_options=option()),
        medicine=MED,
        donors=[donor("DON", [batch("a", 200, 200)])],
        policy=POLICY,
    )
    assert result.recipient.data_quality_status is DataQualityStatus.LIMITED
    assert R.SHORT_WINDOW_INSUFFICIENT not in result.reason_codes
    assert {w.code for w in result.warnings} >= {R.MEDIUM_WINDOW_INSUFFICIENT}
    assert result.recipient.adjusted_adc is not None


def test_unverified_presentation_is_excluded() -> None:
    result = run(
        [donor("DON", [batch("a", 200, 200)])],
        medicine=MedicineInfo(
            "m", StorageRequirement.ROOM_TEMPERATURE, presentation_verified=False
        ),
    )
    assert result.candidates == ()
    assert R.DATA_INSUFFICIENT in result.reason_codes


# --- donor facility / route / storage checks --------------------------------------------------


def test_closed_donor_route_and_storage_failures_list_every_code() -> None:
    closed = donor("CLO", [batch("a", 200, 200)], status=FacilityStatus.TEMPORARILY_CLOSED)
    no_route = donor("NOR", [batch("a", 200, 200)], transit=None)
    down = donor("DWN", [batch("a", 200, 200)], route_status=RouteStatus.UNAVAILABLE)
    result = run([closed, no_route, down])
    codes = {c.donor.code: c.reason_codes for c in result.candidates}
    assert codes["CLO"] == (R.DONOR_CLOSED_OR_INACTIVE,)
    assert codes["NOR"] == (R.NO_TRANSPORT_ROUTE,)
    assert codes["DWN"] == (R.TRANSPORT_ROUTE_UNAVAILABLE,)
    assert all(c.status is CandidateStatus.REJECTED for c in result.candidates)
    no_route_c = next(c for c in result.candidates if c.donor.code == "NOR")
    assert no_route_c.route is None and no_route_c.estimated_arrival_date is None


def test_cold_chain_needs_capable_route_and_recipient_storage() -> None:
    ok = donor("OK", [batch("a", 200, 200)])
    warm_route = donor("WRM", [batch("a", 200, 200)], cold_route=False)
    result = run([ok, warm_route], medicine=COLD)
    by = {c.donor.code: c for c in result.candidates}
    assert by["OK"].status is CandidateStatus.FEASIBLE
    assert by["WRM"].reason_codes == (R.STORAGE_REQUIREMENT_UNSUPPORTED,)
    no_cold = run([ok], medicine=COLD, recipient=fac("REC", cold=False))
    assert only(no_cold).reason_codes == (R.STORAGE_REQUIREMENT_UNSUPPORTED,)


def test_transport_beyond_horizon_is_rejected() -> None:
    c = only(run([donor("FAR", [batch("a", 200, 200)], transit=40)], horizon=30))
    assert R.TRANSPORT_EXCEEDS_SHORTAGE_WINDOW in c.reason_codes
    assert c.status is CandidateStatus.REJECTED


def test_protected_breach_when_donor_stock_is_below_protection() -> None:
    c = only(run([donor("DON", [batch("a", 17, 200)])]))  # protected 17 == usable -> surplus 0
    assert R.DONOR_PROTECTED_STOCK_BREACH in c.reason_codes
    assert c.donor_surplus == 0 and c.transfer_quantity == 0


def test_unknown_donor_lead_time_uses_policy_fallback_with_warning() -> None:
    no_lead = DonorInput(
        fac("DON"), route(1), PairData(batches=(batch("a", 200, 200),), consumption=demand(1))
    )
    c = only(run([no_lead]))
    assert c.donor_protected_quantity == 37  # 1 * (30 fallback + 7)
    assert R.LEAD_TIME_UNKNOWN in {w.code for w in c.warnings}


# --- donor post-transfer safety (R4.10) and expiry rescue -------------------------------------


def test_donor_safety_binary_search_reduces_quantity() -> None:
    # Donor rate 5, W = 17, protected 85. Batch a (100) expires D+9: usable, not transfer-eligible,
    # and 55 of it expire unused. Batch b = 85. Surplus 100 would allow taking all 85 of b, which
    # would leave unmet demand after a expires; only 45 may leave (b must still cover 8 days * 5).
    don = donor("DON", [batch("a", 100, 9), batch("b", 85, 300)], rate=5)
    c = only(run([don], recipient_rate=100))
    assert c.donor_surplus == 100
    assert c.transfer_quantity == 45
    assert c.status is CandidateStatus.FEASIBLE
    assert c.donor_usable_available_after == 185 - 45 >= c.donor_protected_quantity  # type: ignore[operator]


def test_units_rescued_from_expiry_counts_donor_residual_removed() -> None:
    # Donor rate 5, a = 100 expiring D+10 would strand 50 units (10 days * 5 consumed). Sending 100
    # of a rescues those 50. Recipient absorbs a on D+2 only (cutoff D+3) at 100/day.
    don = donor("DON", [batch("a", 100, 10), batch("b", 85, 300)], rate=5)
    c = only(run([don], recipient_rate=100))
    assert c.units_rescued_from_expiry == 50
    assert c.transfer_quantity == 100
    assert {b.batch_id: b.quantity for b in c.batches} == {"a": 100}


# --- ranking ----------------------------------------------------------------------------------


def test_ranking_is_r7_and_rejected_candidates_come_last() -> None:
    own = [batch("own", 100, 300)]  # recipient lasts until D+10 -> preventive when A <= D+10
    big = donor("BIG", [batch("a", 400, 200)], transit=1)
    small = donor("SML", [batch("a", 60, 200)], transit=1)
    tie = donor("AAA", [batch("a", 60, 200)], transit=1)
    late = donor("LAT", [batch("a", 2000, 200)], transit=12)  # A = D+14 > stockout D+10
    closed = donor("CLO", [batch("a", 400, 200)], status=FacilityStatus.INACTIVE)
    blocked = donor("BLK", [batch("a", 17, 200)])
    result = run([late, closed, small, big, blocked, tie], recipient_batches=own)
    order = [c.donor.code for c in result.candidates]
    assert order == ["BIG", "AAA", "SML", "LAT", "BLK", "CLO"]
    statuses = [c.status for c in result.candidates]
    assert statuses == [CandidateStatus.FEASIBLE] * 4 + [CandidateStatus.REJECTED] * 2
    preventive = [c.is_preventive for c in result.candidates[:4]]
    assert preventive == [True, True, True, False]
    assert all(c.reason_codes for c in result.candidates if c.status is CandidateStatus.REJECTED)


def test_recipient_is_never_its_own_donor() -> None:
    self_donor = DonorInput(RECIPIENT, route(1), pair([batch("a", 200, 200)], 1))
    assert run([self_donor]).candidates == ()


def test_horizon_bounds_are_validated() -> None:
    with pytest.raises(ValueError):
        run([], horizon=6)
    with pytest.raises(ValueError):
        run([], horizon=91)


# --- R8 recipient search for one batch --------------------------------------------------------


def test_recipient_options_are_restricted_to_the_single_batch() -> None:
    don = donor("DON", [batch("a", 400, 30), batch("b", 400, 300)], rate=1)
    needy = RecipientInput(fac("NEE"), route(1), pair([], 10))
    satisfied = RecipientInput(fac("SAT"), route(1), pair([batch("x", 5000, 300)], 10))
    cold_blind = RecipientInput(fac("CLD", cold=False), None, pair([], 10))
    unknown = RecipientInput(fac("UNK"), route(1), pair([], None))
    result = find_recipient_options(
        as_of=D,
        donor=don.facility,
        donor_data=don.data,
        batch_id="a",
        medicine=MED,
        recipients=[
            unknown,
            satisfied,
            cold_blind,
            needy,
            RecipientInput(don.facility, None, don.data),
        ],
        policy=POLICY,
    )
    by = {c.recipient.code: c for c in result.candidates}
    assert set(by) == {"NEE", "SAT", "CLD", "UNK"}  # the donor itself is skipped
    assert result.candidates[0].recipient.code == "NEE"
    # a expires D+30 -> cutoff D+23; recipient consumes D+2..D+22 = 21 days * 10 = 210 of a.
    assert by["NEE"].status is CandidateStatus.FEASIBLE
    assert by["NEE"].absorbable_units == 210
    assert by["NEE"].transfer_quantity == 210  # < surplus 783, < gap 280, batch 400, absorbable 210
    assert by["NEE"].recipient_gap == 300
    assert by["SAT"].reason_codes == (R.NO_RECIPIENT_GAP,)
    assert by["UNK"].reason_codes == (R.DATA_INSUFFICIENT,)
    assert by["CLD"].reason_codes == (R.NO_TRANSPORT_ROUTE,)
    assert [c.status for c in result.candidates] == [CandidateStatus.FEASIBLE] + [
        CandidateStatus.REJECTED
    ] * 3
