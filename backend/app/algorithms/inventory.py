"""Inventory quantities (Q1-Q5), batch eligibility (B1-B3, B5) and inbound classification (Q9-Q12).

Pure functions: standard library, `app.algorithms.enums` and `app.algorithms.types` only.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from app.algorithms.enums import (
    BatchStatus,
    InboundClassification,
    InboundSourceType,
    ReasonCode,
    ShipmentStatus,
    TransferStatus,
)
from app.algorithms.types import (
    Arrival,
    BatchState,
    ClassifiedInbound,
    InboundEvent,
    Lot,
    QuantityBreakdown,
)


def is_expired(expires_on: date | None, day: date) -> bool:
    """B1 - expired on `day` iff `expires_on <= day`. Unknown expiry is not 'expired' here."""
    return expires_on is not None and expires_on <= day


def is_usable(batch: BatchState, day: date) -> bool:
    """B2/B5 - status available AND expiry known AND expiry strictly after `day`."""
    return (
        batch.status is BatchStatus.AVAILABLE
        and batch.expires_on is not None
        and batch.expires_on > day
    )


def _check_unique(batches: Sequence[BatchState]) -> None:
    seen: set[str] = set()
    for batch in batches:
        if batch.batch_id in seen:
            raise ValueError(f"duplicate batch_id: {batch.batch_id}")
        seen.add(batch.batch_id)


def quantity_breakdown(batches: Sequence[BatchState], as_of: date) -> QuantityBreakdown:
    """Q1-Q5. Reservations are subtracted exactly once, over usable batches only (Q3/Q4)."""
    _check_unique(batches)
    on_hand_total = 0
    usable = 0
    reserved = 0
    blocked = 0
    expired = 0
    for batch in batches:
        on_hand_total += batch.on_hand
        if is_usable(batch, as_of):
            usable += batch.on_hand
            reserved += batch.reserved
        elif batch.status is not BatchStatus.AVAILABLE:
            blocked += batch.on_hand
        elif is_expired(batch.expires_on, as_of):
            expired += batch.on_hand
    return QuantityBreakdown(
        on_hand_total=on_hand_total,
        usable_quantity=usable,
        reserved_quantity=reserved,
        usable_available_quantity=usable - reserved,
        blocked_quantity=blocked,
        expired_quantity=expired,
    )


def usable_lots(batches: Sequence[BatchState], as_of: date) -> tuple[Lot, ...]:
    """One FEFO-sorted lot per usable batch; reserved units are excluded (B3, E5, P4)."""
    _check_unique(batches)
    lots = [
        Lot(lot_key=b.batch_id, units=b.available, expires_on=b.expires_on)
        for b in batches
        if is_usable(b, as_of)
    ]
    lots.sort(key=lambda lot: (lot.expires_on or date.max, lot.lot_key))
    return tuple(lots)


_COUNTED_SHIPMENT = (ShipmentStatus.CONFIRMED, ShipmentStatus.DELAYED)
_PROPOSED_TRANSFER = (TransferStatus.DRAFT, TransferStatus.PROPOSED)


def _classify_one(event: InboundEvent, as_of: date) -> ClassifiedInbound:
    if event.source_type is InboundSourceType.SUPPLIER_SHIPMENT:
        s_status = event.shipment_status
        if s_status is ShipmentStatus.PLANNED:
            return ClassifiedInbound(event, InboundClassification.PROPOSED, False)
        if s_status not in _COUNTED_SHIPMENT:
            raise ValueError(f"terminal shipment status not allowed: {s_status}")
    else:
        t_status = event.transfer_status
        if t_status is TransferStatus.APPROVED:
            return ClassifiedInbound(event, InboundClassification.CONDITIONAL, False)
        if t_status in _PROPOSED_TRANSFER:
            return ClassifiedInbound(event, InboundClassification.PROPOSED, False)
        if t_status is not TransferStatus.DISPATCHED_SIMULATED:
            raise ValueError(f"terminal transfer status not allowed: {t_status}")
    if event.expected_arrival_date < as_of:
        return ClassifiedInbound(
            event, InboundClassification.OVERDUE, False, (ReasonCode.INBOUND_OVERDUE,)
        )
    return ClassifiedInbound(event, InboundClassification.CONFIRMED, True)


def classify_inbound(events: Sequence[InboundEvent], as_of: date) -> tuple[ClassifiedInbound, ...]:
    """Q9-Q12 classification; input order preserved. Duplicate identities raise ValueError."""
    seen: set[tuple[InboundSourceType, str, str | None]] = set()
    result: list[ClassifiedInbound] = []
    for event in events:
        identity = (event.source_type, event.source_id, event.lot_key)
        if identity in seen:
            raise ValueError(f"duplicate inbound event: {identity}")
        seen.add(identity)
        result.append(_classify_one(event, as_of))
    return tuple(result)


def inbound_arrivals(classified: Sequence[ClassifiedInbound]) -> tuple[Arrival, ...]:
    """Counted (Q9) inbound only, as projection arrivals sorted by (date, lot_key)."""
    arrivals = [
        Arrival(
            c.event.expected_arrival_date,
            Lot(
                lot_key=(
                    f"{c.event.source_type.value}:{c.event.source_id}:{c.event.lot_key or '-'}"
                ),
                units=c.event.quantity,
                expires_on=c.event.expires_on,
            ),
        )
        for c in classified
        if c.counted
    ]
    arrivals.sort(key=lambda a: (a.arrival_date, a.lot.lot_key))
    return tuple(arrivals)
