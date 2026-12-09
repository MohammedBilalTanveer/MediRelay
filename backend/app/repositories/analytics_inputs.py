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
        select(
            InventoryBatch.id,
            InventoryBatch.facility_id,
            InventoryBatch.medicine_id,
            InventoryBatch.batch_number,
            InventoryBatch.expires_on,
            InventoryBatch.on_hand_quantity,
            InventoryBatch.reserved_quantity,
            InventoryBatch.status,
            InventoryBatch.manufactured_on,
        ).order_by(InventoryBatch.expires_on, InventoryBatch.id),
        InventoryBatch.facility_id,
        InventoryBatch.medicine_id,
        facility_ids,
        medicine_ids,
    )
    for (
        batch_id,
        facility_id,
        medicine_id,
        batch_number,
        expires_on,
        on_hand,
        reserved,
        status,
        manufactured_on,
    ) in session.execute(batch_stmt):
        batches[(facility_id, medicine_id)].append(
            BatchState(
                batch_id=str(batch_id),
                batch_number=batch_number,
                expires_on=expires_on,
                on_hand=on_hand,
                reserved=reserved,
                status=BatchStatus(status),
                manufactured_on=manufactured_on,
            )
        )

    consumption: dict[PairKey, list[ConsumptionRecord]] = defaultdict(list)
    window_start = as_of - timedelta(days=HISTORY_WINDOW_DAYS)
    consumption_stmt = _scoped(
        select(
            ConsumptionRow.facility_id,
            ConsumptionRow.medicine_id,
            ConsumptionRow.consumption_date,
            ConsumptionRow.quantity_consumed,
            ConsumptionRow.data_status,
        )
        .where(ConsumptionRow.consumption_date >= window_start)
        .where(ConsumptionRow.consumption_date < as_of)
        .order_by(ConsumptionRow.consumption_date),
        ConsumptionRow.facility_id,
        ConsumptionRow.medicine_id,
        facility_ids,
        medicine_ids,
    )
    for facility_id, medicine_id, day, quantity, data_status in session.execute(consumption_stmt):
        consumption[(facility_id, medicine_id)].append(
            ConsumptionRecord(
                day=day,
                quantity=quantity,
                data_status=ConsumptionDataStatus(data_status),
            )
        )

    inbound: dict[PairKey, list[InboundEvent]] = defaultdict(list)
    shipment_stmt = _scoped(
        select(
            IncomingShipment.id,
            IncomingShipment.facility_id,
            IncomingShipment.medicine_id,
            IncomingShipment.quantity,
            IncomingShipment.expected_arrival_date,
            IncomingShipment.status,
            IncomingShipment.reference_code,
        )
        .where(IncomingShipment.status.in_([s.value for s in OPEN_SHIPMENT_STATUSES]))
        .order_by(IncomingShipment.expected_arrival_date, IncomingShipment.reference_code),
        IncomingShipment.facility_id,
        IncomingShipment.medicine_id,
        facility_ids,
        medicine_ids,
    )
    for (
        shipment_id,
        facility_id,
        medicine_id,
        quantity,
        expected_arrival_date,
        status,
        reference_code,
    ) in session.execute(shipment_stmt):
        inbound[(facility_id, medicine_id)].append(
            InboundEvent(
                source_type=InboundSourceType.SUPPLIER_SHIPMENT,
                source_id=str(shipment_id),
                reference_code=reference_code,
                quantity=quantity,
                expected_arrival_date=expected_arrival_date,
                shipment_status=ShipmentStatus(status),
            )
        )
    transfer_stmt = _scoped(
        select(
            TransferProposal.id,
            TransferProposal.recipient_facility_id,
            TransferProposal.medicine_id,
            TransferProposal.proposal_code,
            TransferProposal.status,
            TransferProposal.expected_arrival_date,
            TransferProposal.proposed_arrival_date,
            TransferItem.quantity,
            TransferItem.expiry_date_at_proposal,
            TransferItem.inventory_batch_id,
        )
        .join(TransferItem, TransferItem.transfer_proposal_id == TransferProposal.id)
        .where(TransferProposal.status.in_([s.value for s in OPEN_TRANSFER_STATUSES]))
        .order_by(TransferProposal.proposal_code, TransferItem.inventory_batch_id),
        TransferProposal.recipient_facility_id,
        TransferProposal.medicine_id,
        facility_ids,
        medicine_ids,
    )
    for (
        proposal_id,
        facility_id,
        medicine_id,
        proposal_code,
        status,
        transfer_expected_arrival_date,
        proposed_arrival_date,
        quantity,
        transfer_expiry_date,
        batch_id,
    ) in session.execute(transfer_stmt):
        inbound[(facility_id, medicine_id)].append(
            InboundEvent(
                source_type=InboundSourceType.TRANSFER,
                source_id=str(proposal_id),
                reference_code=proposal_code,
                quantity=quantity,
                expected_arrival_date=transfer_expected_arrival_date or proposed_arrival_date,
                transfer_status=TransferStatus(status),
                expires_on=transfer_expiry_date,
                lot_key=str(batch_id),
            )
        )

    options: dict[PairKey, list[SupplierOption]] = defaultdict(list)
    lead_stmt = _scoped(
        select(
            SupplierLeadTime.facility_id,
            SupplierLeadTime.medicine_id,
            Supplier.id,
            Supplier.code,
            Supplier.status,
            SupplierLeadTime.lead_time_days,
            SupplierLeadTime.effective_from,
            SupplierLeadTime.effective_to,
            SupplierLeadTime.minimum_order_quantity,
            SupplierLeadTime.pack_size,
        )
        .join(Supplier, Supplier.id == SupplierLeadTime.supplier_id)
        .order_by(Supplier.code, SupplierLeadTime.effective_from),
        SupplierLeadTime.facility_id,
        SupplierLeadTime.medicine_id,
        facility_ids,
        medicine_ids,
    )
    for (
        facility_id,
        medicine_id,
        supplier_id,
        supplier_code,
        supplier_status,
        lead_time_days,
        effective_from,
        effective_to,
        minimum_order_quantity,
        pack_size,
    ) in session.execute(lead_stmt):
        options[(facility_id, medicine_id)].append(
            SupplierOption(
                supplier_id=str(supplier_id),
                supplier_code=supplier_code,
                supplier_active=supplier_status == SupplierStatus.ACTIVE.value,
                lead_time_days=lead_time_days,
                effective_from=effective_from,
                effective_to=effective_to,
                minimum_order_quantity=minimum_order_quantity,
                pack_size=pack_size,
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
