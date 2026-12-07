"""B1-B3, B5, Q1-Q5 and Q9-Q12 (hand-calculated expectations)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.algorithms.enums import (
    BatchStatus,
    InboundClassification,
    InboundSourceType,
    ReasonCode,
    ShipmentStatus,
    TransferStatus,
)
from app.algorithms.inventory import (
    classify_inbound,
    inbound_arrivals,
    is_expired,
    is_usable,
    quantity_breakdown,
    usable_lots,
)
from app.algorithms.types import Arrival, BatchState, InboundEvent, Lot

D = date(2026, 12, 7)


def batch(
    batch_id: str,
    expires_on: date | None,
    on_hand: int,
    reserved: int = 0,
    status: BatchStatus = BatchStatus.AVAILABLE,
) -> BatchState:
    return BatchState(batch_id, f"N-{batch_id}", expires_on, on_hand, reserved, status)


def shipment(source_id: str, status: ShipmentStatus, arrival: date, qty: int = 100) -> InboundEvent:
    return InboundEvent(
        InboundSourceType.SUPPLIER_SHIPMENT, source_id, f"SHP-{source_id}", qty, arrival,
        shipment_status=status,
    )  # fmt: skip


def transfer(
    source_id: str,
    status: TransferStatus,
    arrival: date,
    qty: int = 50,
    lot_key: str | None = "L1",
    expires_on: date | None = date(2027, 6, 1),
) -> InboundEvent:
    return InboundEvent(
        InboundSourceType.TRANSFER, source_id, f"TRF-{source_id}", qty, arrival,
        transfer_status=status, expires_on=expires_on, lot_key=lot_key,
    )  # fmt: skip


# --- B1 / B2 ---------------------------------------------------------------


def test_b1_expiry_day_is_expired() -> None:
    assert is_expired(D, D)
    assert is_expired(D - timedelta(days=1), D)
    assert not is_expired(D + timedelta(days=1), D)
    assert not is_expired(None, D)


def test_b2_usable_boundary_and_unknown_expiry() -> None:
    assert not is_usable(batch("a", D, 10), D)
    assert is_usable(batch("a", D + timedelta(days=1), 10), D)
    assert not is_usable(batch("a", None, 10), D)


@pytest.mark.parametrize(
    "status",
    [BatchStatus.QUARANTINED, BatchStatus.RECALLED, BatchStatus.DAMAGED, BatchStatus.BLOCKED],
)
def test_b5_non_available_status_not_usable(status: BatchStatus) -> None:
    assert not is_usable(batch("a", D + timedelta(days=100), 10, status=status), D)


# --- Q1-Q5 -----------------------------------------------------------------


def test_quantity_breakdown_q4_arithmetic() -> None:
    batches = [
        batch("ok1", D + timedelta(days=30), 100, reserved=20),
        batch("ok2", D + timedelta(days=60), 50, reserved=0),
        batch("quar", D + timedelta(days=60), 7, reserved=3, status=BatchStatus.QUARANTINED),
        batch("recall", D + timedelta(days=60), 11, status=BatchStatus.RECALLED),
        batch("dmg", D + timedelta(days=60), 13, status=BatchStatus.DAMAGED),
        batch("blk", D + timedelta(days=60), 17, status=BatchStatus.BLOCKED),
        batch("exp", D, 5),
        batch("old", D - timedelta(days=3), 9),
    ]
    q = quantity_breakdown(batches, D)
    assert q.on_hand_total == 100 + 50 + 7 + 11 + 13 + 17 + 5 + 9  # 212
    assert q.usable_quantity == 150
    assert q.reserved_quantity == 20  # quarantined batch's 3 reserved are NOT counted
    assert q.usable_available_quantity == 130
    assert q.blocked_quantity == 48
    assert q.expired_quantity == 14


def test_quantity_breakdown_empty_and_duplicates() -> None:
    q = quantity_breakdown([], D)
    assert (q.on_hand_total, q.usable_available_quantity) == (0, 0)
    with pytest.raises(ValueError):
        quantity_breakdown([batch("x", D, 1), batch("x", D, 1)], D)


def test_unknown_expiry_counts_only_in_total() -> None:
    q = quantity_breakdown([batch("u", None, 40)], D)
    assert (q.on_hand_total, q.usable_quantity, q.blocked_quantity, q.expired_quantity) == (
        40,
        0,
        0,
        0,
    )


# --- usable_lots -----------------------------------------------------------


def test_usable_lots_exclude_reserved_units_and_sort_fefo() -> None:
    batches = [
        batch("b", D + timedelta(days=50), 40, reserved=10),
        batch("a", D + timedelta(days=50), 30),
        batch("c", D + timedelta(days=10), 20, reserved=5),
        batch("x", D, 99),
        batch("q", D + timedelta(days=5), 99, status=BatchStatus.QUARANTINED),
    ]
    lots = usable_lots(batches, D)
    assert lots == (
        Lot("c", 15, D + timedelta(days=10)),
        Lot("a", 30, D + timedelta(days=50)),
        Lot("b", 30, D + timedelta(days=50)),
    )


# --- Q9-Q12 ----------------------------------------------------------------


@pytest.mark.parametrize("status", [ShipmentStatus.CONFIRMED, ShipmentStatus.DELAYED])
def test_shipment_confirmed_or_delayed_counted(status: ShipmentStatus) -> None:
    for arrival in (D, D + timedelta(days=5)):
        (c,) = classify_inbound([shipment("s", status, arrival)], D)
        assert c.classification is InboundClassification.CONFIRMED
        assert c.counted
        assert c.reason_codes == ()


def test_dispatched_transfer_counted() -> None:
    (c,) = classify_inbound([transfer("t", TransferStatus.DISPATCHED_SIMULATED, D)], D)
    assert (c.classification, c.counted) == (InboundClassification.CONFIRMED, True)


def test_overdue_not_counted() -> None:
    late = D - timedelta(days=1)
    events = [
        shipment("s", ShipmentStatus.DELAYED, late),
        transfer("t", TransferStatus.DISPATCHED_SIMULATED, late),
    ]
    for c in classify_inbound(events, D):
        assert c.classification is InboundClassification.OVERDUE
        assert not c.counted
        assert c.reason_codes == (ReasonCode.INBOUND_OVERDUE,)


def test_approved_transfer_is_conditional() -> None:
    (c,) = classify_inbound([transfer("t", TransferStatus.APPROVED, D + timedelta(days=3))], D)
    assert (c.classification, c.counted) == (InboundClassification.CONDITIONAL, False)


def test_proposed_statuses_not_counted() -> None:
    events = [
        transfer("t1", TransferStatus.DRAFT, D),
        transfer("t2", TransferStatus.PROPOSED, D),
        shipment("s", ShipmentStatus.PLANNED, D),
    ]
    results = classify_inbound(events, D)
    assert [c.classification for c in results] == [InboundClassification.PROPOSED] * 3
    assert not any(c.counted for c in results)


def test_input_order_preserved() -> None:
    events = [
        shipment("z", ShipmentStatus.CONFIRMED, D + timedelta(days=9)),
        shipment("a", ShipmentStatus.CONFIRMED, D + timedelta(days=1)),
    ]
    assert [c.event.source_id for c in classify_inbound(events, D)] == ["z", "a"]


@pytest.mark.parametrize(
    "event",
    [
        shipment("s", ShipmentStatus.RECEIVED, D),
        shipment("s", ShipmentStatus.CANCELLED, D),
        transfer("t", TransferStatus.REJECTED, D),
        transfer("t", TransferStatus.CANCELLED, D),
        transfer("t", TransferStatus.RECEIVED_SIMULATED, D),
    ],
)
def test_terminal_statuses_rejected(event: InboundEvent) -> None:
    with pytest.raises(ValueError):
        classify_inbound([event], D)


def test_duplicate_inbound_identity_rejected() -> None:
    with pytest.raises(ValueError):
        classify_inbound(
            [
                shipment("s", ShipmentStatus.CONFIRMED, D),
                shipment("s", ShipmentStatus.CONFIRMED, D + timedelta(days=1)),
            ],
            D,
        )
    # same transfer, different lot lines is NOT a duplicate
    classify_inbound(
        [
            transfer("t", TransferStatus.APPROVED, D, lot_key="L1"),
            transfer("t", TransferStatus.APPROVED, D, lot_key="L2"),
        ],
        D,
    )


def test_inbound_arrivals_only_counted_sorted() -> None:
    later = D + timedelta(days=9)
    sooner = D + timedelta(days=2)
    classified = classify_inbound(
        [
            shipment("s1", ShipmentStatus.CONFIRMED, later, qty=100),
            transfer("t1", TransferStatus.DISPATCHED_SIMULATED, sooner, qty=50),
            transfer("t2", TransferStatus.APPROVED, sooner),
            shipment("s2", ShipmentStatus.PLANNED, sooner),
            shipment("s3", ShipmentStatus.CONFIRMED, D - timedelta(days=1)),
        ],
        D,
    )
    assert inbound_arrivals(classified) == (
        Arrival(sooner, Lot("transfer:t1:L1", 50, date(2027, 6, 1))),
        Arrival(later, Lot("supplier_shipment:s1:-", 100, None)),
    )


# --- WA-R1 edge cases -----------------------------------------------------------------------


def test_reservations_on_non_usable_batches_not_subtracted() -> None:
    q = quantity_breakdown(
        [
            batch("ok", D + timedelta(days=5), 100, 30),
            batch("exp", D, 50, 20),
            batch("rec", D + timedelta(days=5), 40, 10, BatchStatus.RECALLED),
        ],
        D,
    )
    assert q.reserved_quantity == 30
    assert q.usable_available_quantity == 70
    assert q.expired_quantity == 50
    assert q.blocked_quantity == 40
    assert usable_lots([batch("exp", D, 50, 20)], D) == ()


def test_usable_lots_fefo_tie_by_batch_id_and_fully_reserved_batch_has_zero_units() -> None:
    exp = D + timedelta(days=9)
    lots = usable_lots([batch("b", exp, 10), batch("a", exp, 10), batch("c", exp, 5, 5)], D)
    assert [lot.lot_key for lot in lots] == ["a", "b", "c"]
    assert lots[2].units == 0


def test_non_positive_inbound_quantity_rejected() -> None:
    with pytest.raises(ValueError):
        shipment("s", ShipmentStatus.CONFIRMED, D, qty=-5)
    with pytest.raises(ValueError):
        shipment("s", ShipmentStatus.CONFIRMED, D, qty=0)
