"""Batch-level inventory (API_CONTRACT §3.6). Read-only in M3."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query
from sqlalchemy import Select, UnaryExpression, or_, select

from app.algorithms.enums import BatchStatus, MovementType, ReservationStatus
from app.algorithms.inventory import is_expired, is_usable
from app.algorithms.types import BatchState
from app.api.deps import ClockDep, CurrentUserDep, DbSession
from app.api.pagination import PageDep, count_rows
from app.core.errors import NotFoundError
from app.core.permissions import Permission
from app.models import (
    Facility,
    InventoryBatch,
    InventoryMovement,
    Medicine,
    StockReservation,
    TransferProposal,
    User,
)
from app.schemas.inventory import BatchDetail, BatchRow, Movement, Reservation
from app.schemas.refs import Page
from app.services.refs import facility_ref, medicine_ref, user_ref

router = APIRouter(prefix="/inventory", tags=["inventory"])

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
    state = BatchState(
        batch_id=str(b.id),
        batch_number=b.batch_number,
        expires_on=b.expires_on,
        on_hand=b.on_hand_quantity,
        reserved=b.reserved_quantity,
        status=BatchStatus(b.status),
        manufactured_on=b.manufactured_on,
    )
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


def _base() -> Select[InventoryBatch, Facility, Medicine]:
    return (
        select(InventoryBatch, Facility, Medicine)
        .join(Facility, Facility.id == InventoryBatch.facility_id)
        .join(Medicine, Medicine.id == InventoryBatch.medicine_id)
    )


@router.get("", response_model=Page[BatchRow])
def list_batches(
    current: CurrentUserDep,
    session: DbSession,
    clock: ClockDep,
    paging: PageDep,
    facility_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
    status: BatchStatus | None = None,
    expiring_within_days: Annotated[int | None, Query(ge=0, le=3650)] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    sort: SortKey = "expires_on",
) -> Page[BatchRow]:
    current.require(Permission.NETWORK_READ)
    as_of = clock.today()
    stmt = _base()
    if facility_id is not None:
        current.ensure_facility(facility_id)
        stmt = stmt.where(InventoryBatch.facility_id == facility_id)
    scope = current.facility_scope()
    if scope is not None:
        stmt = stmt.where(InventoryBatch.facility_id.in_(scope))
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
    batch_id: uuid.UUID, current: CurrentUserDep, session: DbSession, clock: ClockDep
) -> BatchDetail:
    current.require(Permission.NETWORK_READ)
    found = session.execute(_base().where(InventoryBatch.id == batch_id)).one_or_none()
    if found is None:
        raise NotFoundError("Batch not found.")
    batch, facility, medicine = found
    current.ensure_facility(facility.id)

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
            actor=user_ref(actor) if actor is not None else None,
        )
        for mv, actor in session.execute(
            select(InventoryMovement, User)
            .outerjoin(User, User.id == InventoryMovement.actor_user_id)
            .where(InventoryMovement.inventory_batch_id == batch.id)
            .order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
            .limit(MOVEMENT_LIMIT)
        )
    ]
    return BatchDetail(
        **_row(batch, facility, medicine, clock.today()).model_dump(),
        reservations=reservations,
        movements=movements,
    )
