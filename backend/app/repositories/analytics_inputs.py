"""Bulk loaders that turn database rows into pure-algorithm inputs (no business rules here).

One query per table for the whole requested scope (no N+1). Pairs = every (facility, medicine)
with at least one batch or one consumption record in the 90-day window (SC3 definition).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    InboundSourceType,
    ShipmentStatus,
    SupplierStatus,
    TransferStatus,
)
from app.algorithms.types import BatchState, ConsumptionRecord, InboundEvent, SupplierOption
from app.models import ConsumptionRecord as ConsumptionRow
from app.models import (
    IncomingShipment,
    InventoryBatch,
    Supplier,
    SupplierLeadTime,
    TransferItem,
    TransferProposal,
)

PairKey = tuple[uuid.UUID, uuid.UUID]  # (facility_id, medicine_id)
HISTORY_WINDOW_DAYS = 90

# Inbound that can still arrive; terminal statuses are never algorithm inputs.
OPEN_SHIPMENT_STATUSES = (ShipmentStatus.PLANNED, ShipmentStatus.CONFIRMED, ShipmentStatus.DELAYED)
OPEN_TRANSFER_STATUSES = (
    TransferStatus.DRAFT,
    TransferStatus.PROPOSED,
    TransferStatus.APPROVED,
    TransferStatus.DISPATCHED_SIMULATED,
)


@dataclass(frozen=True, slots=True)
class PairInputs:
    facility_id: uuid.UUID
    medicine_id: uuid.UUID
    batches: tuple[BatchState, ...]
    consumption: tuple[ConsumptionRecord, ...]
    inbound: tuple[InboundEvent, ...]
    supplier_options: tuple[SupplierOption, ...]


def _scoped[S: Select[*tuple[Any, ...]]](
    statement: S,
    facility_column: InstrumentedAttribute[uuid.UUID],
    medicine_column: InstrumentedAttribute[uuid.UUID],
    facility_ids: Collection[uuid.UUID] | None,
    medicine_ids: Collection[uuid.UUID] | None,
) -> S:
    if facility_ids is not None:
        statement = statement.where(facility_column.in_(facility_ids))
    if medicine_ids is not None:
        statement = statement.where(medicine_column.in_(medicine_ids))
    return statement


def load_pair_inputs(
    session: Session,
    as_of: date,
    *,
    facility_ids: Collection[uuid.UUID] | None = None,
    medicine_ids: Collection[uuid.UUID] | None = None,
) -> dict[PairKey, PairInputs]:
    """Algorithm inputs for every pair in scope, keyed by (facility_id, medicine_id)."""
    batches: dict[PairKey, list[BatchState]] = defaultdict(list)
    batch_stmt = _scoped(
        select(InventoryBatch).order_by(InventoryBatch.expires_on, InventoryBatch.id),
        InventoryBatch.facility_id,
        InventoryBatch.medicine_id,
        facility_ids,
        medicine_ids,
    )
    for b in session.scalars(batch_stmt):
        batches[(b.facility_id, b.medicine_id)].append(
            BatchState(
                batch_id=str(b.id),
                batch_number=b.batch_number,
                expires_on=b.expires_on,
                on_hand=b.on_hand_quantity,
                reserved=b.reserved_quantity,
                status=BatchStatus(b.status),
                manufactured_on=b.manufactured_on,
            )
        )

    consumption: dict[PairKey, list[ConsumptionRecord]] = defaultdict(list)
    window_start = as_of - timedelta(days=HISTORY_WINDOW_DAYS)
    consumption_stmt = _scoped(
        select(ConsumptionRow)
        .where(ConsumptionRow.consumption_date >= window_start)
        .where(ConsumptionRow.consumption_date < as_of)
        .order_by(ConsumptionRow.consumption_date),
        ConsumptionRow.facility_id,
        ConsumptionRow.medicine_id,
        facility_ids,
        medicine_ids,
    )
    for c in session.scalars(consumption_stmt):
        consumption[(c.facility_id, c.medicine_id)].append(
            ConsumptionRecord(
                day=c.consumption_date,
                quantity=c.quantity_consumed,
                data_status=ConsumptionDataStatus(c.data_status),
            )
        )

    inbound: dict[PairKey, list[InboundEvent]] = defaultdict(list)
    shipment_stmt = _scoped(
        select(IncomingShipment)
        .where(IncomingShipment.status.in_([s.value for s in OPEN_SHIPMENT_STATUSES]))
        .order_by(IncomingShipment.expected_arrival_date, IncomingShipment.reference_code),
        IncomingShipment.facility_id,
        IncomingShipment.medicine_id,
        facility_ids,
        medicine_ids,
    )
    for s in session.scalars(shipment_stmt):
        inbound[(s.facility_id, s.medicine_id)].append(
            InboundEvent(
                source_type=InboundSourceType.SUPPLIER_SHIPMENT,
                source_id=str(s.id),
                reference_code=s.reference_code,
                quantity=s.quantity,
                expected_arrival_date=s.expected_arrival_date,
                shipment_status=ShipmentStatus(s.status),
            )
        )
    transfer_stmt = _scoped(
        select(TransferProposal, TransferItem)
        .join(TransferItem, TransferItem.transfer_proposal_id == TransferProposal.id)
        .where(TransferProposal.status.in_([s.value for s in OPEN_TRANSFER_STATUSES]))
        .order_by(TransferProposal.proposal_code, TransferItem.inventory_batch_id),
        TransferProposal.recipient_facility_id,
        TransferProposal.medicine_id,
        facility_ids,
        medicine_ids,
    )
    for proposal, item in session.execute(transfer_stmt):
        inbound[(proposal.recipient_facility_id, proposal.medicine_id)].append(
            InboundEvent(
                source_type=InboundSourceType.TRANSFER,
                source_id=str(proposal.id),
                reference_code=proposal.proposal_code,
                quantity=item.quantity,
                expected_arrival_date=(
                    proposal.expected_arrival_date or proposal.proposed_arrival_date
                ),
                transfer_status=TransferStatus(proposal.status),
                expires_on=item.expiry_date_at_proposal,
                lot_key=str(item.inventory_batch_id),
            )
        )

    options: dict[PairKey, list[SupplierOption]] = defaultdict(list)
    lead_stmt = _scoped(
        select(SupplierLeadTime, Supplier)
        .join(Supplier, Supplier.id == SupplierLeadTime.supplier_id)
        .order_by(Supplier.code, SupplierLeadTime.effective_from),
        SupplierLeadTime.facility_id,
        SupplierLeadTime.medicine_id,
        facility_ids,
        medicine_ids,
    )
    for lead, supplier in session.execute(lead_stmt):
        options[(lead.facility_id, lead.medicine_id)].append(
            SupplierOption(
                supplier_id=str(supplier.id),
                supplier_code=supplier.code,
                supplier_active=supplier.status == SupplierStatus.ACTIVE.value,
                lead_time_days=lead.lead_time_days,
                effective_from=lead.effective_from,
                effective_to=lead.effective_to,
                minimum_order_quantity=lead.minimum_order_quantity,
                pack_size=lead.pack_size,
            )
        )

    keys = sorted(set(batches) | set(consumption), key=lambda k: (str(k[0]), str(k[1])))
    return {
        key: PairInputs(
            facility_id=key[0],
            medicine_id=key[1],
            batches=tuple(batches.get(key, ())),
            consumption=tuple(consumption.get(key, ())),
            inbound=tuple(inbound.get(key, ())),
            supplier_options=tuple(options.get(key, ())),
        )
        for key in keys
    }
