"""Builders shared by the stockout-forecast tests: demand 10/day, one supplier with lead time 10,
Policy() defaults (buffer 7, critical window 7, horizon 30), so lead+buffer = 17 and the reorder
point is 170. With U usable units and no inbound, days_until_stockout = floor(U / 10).
"""

from __future__ import annotations

from datetime import date, timedelta

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    InboundSourceType,
    ReasonCode,
    ShipmentStatus,
    TransferStatus,
)
from app.algorithms.forecasting import forecast_stockout
from app.algorithms.types import (
    BatchState,
    ConsumptionRecord,
    InboundEvent,
    Policy,
    StockoutForecast,
    SupplierOption,
)

D = date(2026, 12, 7)
FAR = D + timedelta(days=365)
R = ReasonCode


def day(n: int) -> date:
    return D + timedelta(days=n)


def demand(rate: int = 10) -> list[ConsumptionRecord]:
    return [ConsumptionRecord(day(-o), rate, ConsumptionDataStatus.OBSERVED) for o in range(1, 91)]


def supplier(lead: int | None = 10) -> list[SupplierOption]:
    if lead is None:
        return []
    return [SupplierOption("sup1", "S1", True, lead, date(2020, 1, 1))]


def stock(units: int, reserved: int = 0) -> list[BatchState]:
    if units == 0:
        return []
    return [BatchState("b1", "N1", FAR, units, reserved, BatchStatus.AVAILABLE)]


def run(
    units: int,
    *,
    lead: int | None = 10,
    inbound: list[InboundEvent] | None = None,
    consumption: list[ConsumptionRecord] | None = None,
    horizon: int | None = None,
    reserved: int = 0,
) -> StockoutForecast:
    return forecast_stockout(
        as_of=D,
        batches=stock(units, reserved),
        consumption=demand() if consumption is None else consumption,
        inbound=inbound or [],
        supplier_options=supplier(lead),
        policy=Policy(),
        horizon_days=horizon,
    )


def shipment(sid: str, status: ShipmentStatus, arrival: date, qty: int = 1000) -> InboundEvent:
    return InboundEvent(
        InboundSourceType.SUPPLIER_SHIPMENT, sid, f"SHP-{sid}", qty, arrival,
        shipment_status=status,
    )  # fmt: skip


def transfer(tid: str, status: TransferStatus, arrival: date, qty: int = 1000) -> InboundEvent:
    return InboundEvent(
        InboundSourceType.TRANSFER, tid, f"TRF-{tid}", qty, arrival,
        transfer_status=status, expires_on=FAR, lot_key="L1",
    )  # fmt: skip
