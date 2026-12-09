"""Batch-level inventory (API_CONTRACT §3.6). Read-only in M3."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query
from sqlalchemy import Select, UnaryExpression, or_, select

from app.algorithms.enums import BatchStatus, MovementType, ReservationStatus
from app.algorithms.inventory import is_expired, is_usable, usable_lots
from app.algorithms.types import BatchState
from app.api.deps import (
    ApiAccess,
    ClockDep,
    DbSession,
    DemoActions,
    PolicyDep,
    accessible_facility_ids,
    ensure_facility_access,
    require_permission,
)
from app.api.pagination import PageDep, count_rows
from app.core.errors import NotFoundError, PermissionDeniedError
from app.models import (
    Facility,
    InventoryBatch,
    InventoryMovement,
    Medicine,
    StockReservation,
    TransferProposal,
)
from app.schemas.inventory import BatchDetail, BatchRow, Movement, Reservation
from app.schemas.refs import Page
from app.schemas.workflow import BatchStatusBody
from app.services.batch_status import change_batch_status
from app.services.refs import facility_ref, medicine_ref

router = APIRouter(
    prefix="/inventory",
    tags=["inventory"],
    dependencies=[require_permission("inventory.read")],
)

MOVEMENT_LIMIT = 50
SortKey = Literal[
    "expires_on", "-expires_on", "batch_number", "on_hand_quantity", "-on_hand_quantity"
]
_SORTS: dict[str, tuple[UnaryExpression[Any], UnaryExpression[Any]]] = {
    "expires_on": (InventoryBatch.expires_on.asc(), InventoryBatch.batch_number.asc()),
    "-expires_on": (InventoryBatch.expires_on.desc(), InventoryBatch.batch_number.asc()),
    "batch_number": (InventoryBatch.batch_number.asc(), InventoryBatch.expires_on.asc()),
    "on_hand_quantity": (InventoryBatch.on_hand_quantity.asc(), InventoryBatch.expires_on.asc()),
    "-on_hand_quantity": (InventoryBatch.on_hand_quantity.desc(), InventoryBatch.expires_on.asc()),
}


def _row(b: InventoryBatch, f: Facility, m: Medicine, as_of: date) -> BatchRow:
    state = _batch_state(b)
    return BatchRow(
        id=b.id,
        facility=facility_ref(f),
        medicine=medicine_ref(m),
        batch_number=b.batch_number,
        manufactured_on=b.manufactured_on,
        expires_on=b.expires_on,
        days_to_expiry=(b.expires_on - as_of).days,
        on_hand_quantity=b.on_hand_quantity,
        reserved_quantity=b.reserved_quantity,
        available_quantity=state.available,
        status=state.status,
        is_usable=is_usable(state, as_of),
        is_expired=is_expired(b.expires_on, as_of),
        storage_condition_status=b.storage_condition_status,
        source_reference=b.source_reference,
    )


def _batch_state(b: InventoryBatch) -> BatchState:
    return BatchState(
        batch_id=str(b.id),
        batch_number=b.batch_number,
        expires_on=b.expires_on,
        on_hand=b.on_hand_quantity,
        reserved=b.reserved_quantity,
        status=BatchStatus(b.status),
        manufactured_on=b.manufactured_on,
    )


def _base() -> Select[InventoryBatch, Facility, Medicine]:
    return (
        select(InventoryBatch, Facility, Medicine)
        .join(Facility, Facility.id == InventoryBatch.facility_id)
        .join(Medicine, Medicine.id == InventoryBatch.medicine_id)
    )


@router.get("", response_model=Page[BatchRow])
def list_batches(
    session: DbSession,
    clock: ClockDep,
    paging: PageDep,
    access: ApiAccess,
    facility_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
    status: BatchStatus | None = None,
    expiring_within_days: Annotated[int | None, Query(ge=0, le=3650)] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    sort: SortKey = "expires_on",
) -> Page[BatchRow]:
    as_of = clock.today()
    stmt = _base()
    allowed_facility_ids = accessible_facility_ids(session, access)
    if allowed_facility_ids is not None:
        stmt = stmt.where(InventoryBatch.facility_id.in_(allowed_facility_ids))
    if facility_id is not None:
        stmt = stmt.where(InventoryBatch.facility_id == facility_id)
    if medicine_id is not None:
        stmt = stmt.where(InventoryBatch.medicine_id == medicine_id)
    if status is not None:
        stmt = stmt.where(InventoryBatch.status == status.value)
    if expiring_within_days is not None:
        stmt = stmt.where(InventoryBatch.expires_on <= as_of + timedelta(days=expiring_within_days))
    if search:
        stmt = stmt.where(
            or_(
                InventoryBatch.batch_number.icontains(search, autoescape=True),
                Medicine.name.icontains(search, autoescape=True),
                Medicine.code.icontains(search, autoescape=True),
                Facility.name.icontains(search, autoescape=True),
                Facility.code.icontains(search, autoescape=True),
            )
        )
    stmt = stmt.order_by(*_SORTS[sort], InventoryBatch.id)
    total = count_rows(session, stmt)
    rows = session.execute(stmt.offset(paging.offset).limit(paging.page_size))
    return Page[BatchRow](
        items=[_row(b, f, m, as_of) for b, f, m in rows],
        total=total,
        page=paging.page,
        page_size=paging.page_size,
    )


@router.get("/batches/{batch_id}", response_model=BatchDetail)
def get_batch(
    batch_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    access: ApiAccess,
) -> BatchDetail:
    found = session.execute(_base().where(InventoryBatch.id == batch_id)).one_or_none()
    if found is None:
        raise NotFoundError("Batch not found.")
    batch, facility, medicine = found
    ensure_facility_access(
        facility.id,
        accessible_facility_ids(session, access),
    )
    as_of = clock.today()
    peer_batches = session.scalars(
        select(InventoryBatch)
        .where(
            InventoryBatch.facility_id == batch.facility_id,
            InventoryBatch.medicine_id == batch.medicine_id,
        )
        .order_by(InventoryBatch.expires_on, InventoryBatch.id)
    )
    fefo_lot_ids = [
        lot.lot_key for lot in usable_lots([_batch_state(peer) for peer in peer_batches], as_of)
    ]
    fefo_position = next(
        (
            position
            for position, lot_id in enumerate(fefo_lot_ids, start=1)
            if lot_id == str(batch.id)
        ),
        None,
    )

    reservations = [
        Reservation(
            id=r.id,
            transfer_proposal_id=r.transfer_proposal_id,
            proposal_code=code,
            quantity=r.quantity,
            status=ReservationStatus(r.status),
            created_at=r.created_at,
            released_at=r.released_at,
        )
        for r, code in session.execute(
            select(StockReservation, TransferProposal.proposal_code)
            .join(TransferProposal, TransferProposal.id == StockReservation.transfer_proposal_id)
            .where(StockReservation.inventory_batch_id == batch.id)
            .order_by(StockReservation.created_at.desc(), StockReservation.id)
        )
    ]
    movements = [
        Movement(
            id=mv.id,
            movement_type=MovementType(mv.movement_type),
            quantity_delta=mv.quantity_delta,
            reference_type=mv.reference_type,
            reference_id=mv.reference_id,
            business_date=mv.business_date,
            created_at=mv.created_at,
            actor_label=mv.actor_label,
            actor_user_id=mv.actor_user_id,
        )
        for mv in session.scalars(
            select(InventoryMovement)
            .where(InventoryMovement.inventory_batch_id == batch.id)
            .order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
            .limit(MOVEMENT_LIMIT)
        )
    ]
    return BatchDetail(
        **_row(batch, facility, medicine, as_of).model_dump(),
        fefo_position=fefo_position,
        reservations=reservations,
        movements=movements,
    )


@router.post(
    "/batches/{batch_id}/status",
    response_model=BatchRow,
    dependencies=[DemoActions, require_permission("inventory.batch_status.update")],
)
def set_batch_status(
    batch_id: uuid.UUID,
    body: BatchStatusBody,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> BatchRow:
    """Audited status change (I4); recalled batches cannot return to available (D-045)."""
    batch = session.get(InventoryBatch, batch_id)
    if batch is None:
        raise NotFoundError("Batch not found.")
    ensure_facility_access(
        batch.facility_id,
        accessible_facility_ids(session, access),
    )
    if access is None:
        raise PermissionDeniedError("An authenticated account is required.")
    change_batch_status(
        session,
        clock,
        policy,
        batch_id,
        body.status,
        body.reason,
        access.actor,
    )
    batch, facility, medicine = session.execute(_base().where(InventoryBatch.id == batch_id)).one()
    return _row(batch, facility, medicine, clock.today())
