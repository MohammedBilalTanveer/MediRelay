"""Hypothetical inbound for strategy comparison (DOMAIN_RULES section 11).

"What if these units arrive" is modelled as extra confirmed inbound on the recipient: one
simulated-dispatched transfer line per donor batch and one confirmed supplier shipment per
order, so the single projection engine answers every question and no rule is duplicated.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date

from app.algorithms.enums import InboundSourceType, ShipmentStatus, TransferStatus
from app.algorithms.redistribution import DonorCandidate, PairData
from app.algorithms.strategy_types import PlanProcurement
from app.algorithms.types import InboundEvent


def arrival_date(candidate: DonorCandidate) -> date:
    """Feasible candidates always have a route, so their arrival date is known (R4)."""
    if candidate.estimated_arrival_date is None:
        raise ValueError("a chosen donor candidate must have an estimated arrival date")
    return candidate.estimated_arrival_date


def transfer_events(candidates: Sequence[DonorCandidate]) -> tuple[InboundEvent, ...]:
    """Each chosen donor batch becomes a confirmed transfer line arriving on its arrival date."""
    return tuple(
        InboundEvent(
            source_type=InboundSourceType.TRANSFER,
            source_id=f"strategy:{c.donor.facility_id}",
            reference_code=f"strategy:{c.donor.code}",
            quantity=b.quantity,
            expected_arrival_date=arrival_date(c),
            transfer_status=TransferStatus.DISPATCHED_SIMULATED,
            expires_on=b.expires_on,
            lot_key=b.batch_id,
        )
        for c in candidates
        for b in c.batches
        if b.quantity > 0
    )


def order_event(proc: PlanProcurement) -> tuple[InboundEvent, ...]:
    if proc.suggested_quantity <= 0 or proc.estimated_arrival_date is None:
        return ()  # nothing ordered, or no arrival date to project (PR1)
    return (
        InboundEvent(
            source_type=InboundSourceType.SUPPLIER_SHIPMENT,
            source_id="strategy:procurement",
            reference_code="strategy:procurement",
            quantity=proc.suggested_quantity,
            expected_arrival_date=proc.estimated_arrival_date,
            shipment_status=ShipmentStatus.CONFIRMED,
        ),
    )


def with_inbound(data: PairData, events: Sequence[InboundEvent]) -> PairData:
    return replace(data, inbound=(*data.inbound, *events))
