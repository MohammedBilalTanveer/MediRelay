"""R1-R8 redistribution engine: gap, batch eligibility, inbound and demand data (setup in
`redistribution_support`).
"""

from __future__ import annotations

import pytest

from app.algorithms.enums import (
    BatchStatus,
    CandidateStatus,
    ConsumptionDataStatus,
    DataQualityStatus,
    InboundSourceType,
    ShipmentStatus,
    StorageRequirement,
    TransferStatus,
)
from app.algorithms.redistribution import MedicineInfo, PairData, find_redistribution_options
from app.algorithms.types import ConsumptionRecord, InboundEvent
from tests.unit.redistribution_support import (
    MED,
    POLICY,
    RECIPIENT,
    D,
    R,
    batch,
    day,
    donor,
    only,
    option,
    run,
)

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
