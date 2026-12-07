"""Invariants enforced by the shared algorithm input types (F4, B3, Q9 inputs, L1)."""

from __future__ import annotations

from datetime import date

import pytest

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    InboundSourceType,
    ShipmentStatus,
    TransferStatus,
)
from app.algorithms.types import BatchState, ConsumptionRecord, InboundEvent, Lot, SupplierOption

D = date(2026, 12, 7)


def test_missing_record_has_no_quantity() -> None:
    ConsumptionRecord(D, None, ConsumptionDataStatus.MISSING)
    with pytest.raises(ValueError):
        ConsumptionRecord(D, 0, ConsumptionDataStatus.MISSING)


def test_observed_record_requires_non_negative_quantity() -> None:
    ConsumptionRecord(D, 0, ConsumptionDataStatus.OBSERVED)  # genuine zero is valid
    with pytest.raises(ValueError):
        ConsumptionRecord(D, None, ConsumptionDataStatus.OBSERVED)
    with pytest.raises(ValueError):
        ConsumptionRecord(D, -1, ConsumptionDataStatus.OBSERVED)


def test_batch_available_is_on_hand_minus_reserved() -> None:
    batch = BatchState("b1", "LOT-1", D, on_hand=100, reserved=30, status=BatchStatus.AVAILABLE)
    assert batch.available == 70


@pytest.mark.parametrize(("on_hand", "reserved"), [(-1, 0), (10, -1), (10, 11)])
def test_batch_quantity_invariants(on_hand: int, reserved: int) -> None:
    with pytest.raises(ValueError):
        BatchState(
            "b1", "LOT-1", D, on_hand=on_hand, reserved=reserved, status=BatchStatus.AVAILABLE
        )


def test_inbound_status_must_match_source_type() -> None:
    InboundEvent(
        InboundSourceType.SUPPLIER_SHIPMENT,
        "s1",
        "SHP-1",
        10,
        D,
        shipment_status=ShipmentStatus.CONFIRMED,
    )
    InboundEvent(
        InboundSourceType.TRANSFER,
        "t1",
        "TRF-1",
        10,
        D,
        transfer_status=TransferStatus.DISPATCHED_SIMULATED,
        expires_on=D,
        lot_key="b1",
    )
    with pytest.raises(ValueError):
        InboundEvent(
            InboundSourceType.SUPPLIER_SHIPMENT,
            "s1",
            "SHP-1",
            10,
            D,
            transfer_status=TransferStatus.APPROVED,
        )
    with pytest.raises(ValueError):
        InboundEvent(
            InboundSourceType.TRANSFER,
            "t1",
            "TRF-1",
            10,
            D,
            shipment_status=ShipmentStatus.CONFIRMED,
        )
    with pytest.raises(ValueError):
        InboundEvent(
            InboundSourceType.SUPPLIER_SHIPMENT,
            "s1",
            "SHP-1",
            0,
            D,
            shipment_status=ShipmentStatus.CONFIRMED,
        )


def test_lot_and_supplier_option_validation() -> None:
    with pytest.raises(ValueError):
        Lot("l1", -1, D)
    with pytest.raises(ValueError):
        SupplierOption("s", "SUP-A", True, lead_time_days=0, effective_from=D)
    with pytest.raises(ValueError):
        SupplierOption("s", "SUP-A", True, lead_time_days=14, effective_from=D, pack_size=0)
