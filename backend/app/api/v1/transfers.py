"""Transfers (API_CONTRACT §3.11): proposals and simulated workflow actions (no login, D-044)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter
from fastapi import status as http_status
from sqlalchemy import or_, select

from app.algorithms.enums import TransferStatus
from app.api.deps import ClockDep, DbSession, DemoActions, PolicyDep
from app.api.pagination import PageDep, count_rows
from app.models import TransferProposal
from app.schemas.refs import Page
from app.schemas.workflow import (
    CommentBody,
    EmptyBody,
    ReasonBody,
    TransferCreate,
    TransferDetail,
    TransferSummary,
)
from app.services import transfers as svc
from app.services.refs import load_refs

router = APIRouter(prefix="/transfers", tags=["transfers"])


def _detail(
    session: DbSession, clock: ClockDep, policy: PolicyDep, proposal_id: uuid.UUID
) -> TransferDetail:
    facilities, medicines = load_refs(session)
    return svc.transfer_detail(session, clock, policy, proposal_id, facilities, medicines)


@router.post(
    "",
    response_model=TransferDetail,
    status_code=http_status.HTTP_201_CREATED,
    dependencies=[DemoActions],
)
def create_transfer(
    body: TransferCreate, session: DbSession, clock: ClockDep, policy: PolicyDep
) -> TransferDetail:
    """Validate on live data (T2) and store a `proposed` transfer; nothing is reserved."""
    proposal_id = svc.create_transfer(session, clock, policy, body)
    return _detail(session, clock, policy, proposal_id)


@router.get("", response_model=Page[TransferSummary])
def list_transfers(
    session: DbSession,
    paging: PageDep,
    status: TransferStatus | None = None,
    facility_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
) -> Page[TransferSummary]:
    stmt = select(TransferProposal)
    if status is not None:
        stmt = stmt.where(TransferProposal.status == status.value)
    if facility_id is not None:
        stmt = stmt.where(
            or_(
                TransferProposal.donor_facility_id == facility_id,
                TransferProposal.recipient_facility_id == facility_id,
            )
        )
    if medicine_id is not None:
        stmt = stmt.where(TransferProposal.medicine_id == medicine_id)
    stmt = stmt.order_by(TransferProposal.created_at.desc(), TransferProposal.proposal_code.desc())
    total = count_rows(session, stmt)
    facilities, medicines = load_refs(session)
    rows = session.scalars(stmt.offset(paging.offset).limit(paging.page_size))
    return Page[TransferSummary](
        items=[svc.transfer_summary(p, facilities, medicines) for p in rows],
        total=total,
        page=paging.page,
        page_size=paging.page_size,
    )


@router.get("/{proposal_id}", response_model=TransferDetail)
def get_transfer(
    proposal_id: uuid.UUID, session: DbSession, clock: ClockDep, policy: PolicyDep
) -> TransferDetail:
    return _detail(session, clock, policy, proposal_id)


@router.post("/{proposal_id}/approve", response_model=TransferDetail, dependencies=[DemoActions])
def approve(
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    body: CommentBody | None = None,
) -> TransferDetail:
    svc.approve_transfer(session, clock, policy, proposal_id, body.comment if body else None)
    return _detail(session, clock, policy, proposal_id)


@router.post("/{proposal_id}/reject", response_model=TransferDetail, dependencies=[DemoActions])
def reject(
    proposal_id: uuid.UUID, body: ReasonBody, session: DbSession, clock: ClockDep, policy: PolicyDep
) -> TransferDetail:
    svc.reject_transfer(session, clock, policy, proposal_id, body.reason)
    return _detail(session, clock, policy, proposal_id)


@router.post("/{proposal_id}/cancel", response_model=TransferDetail, dependencies=[DemoActions])
def cancel(
    proposal_id: uuid.UUID, body: ReasonBody, session: DbSession, clock: ClockDep, policy: PolicyDep
) -> TransferDetail:
    svc.cancel_transfer(session, clock, policy, proposal_id, body.reason)
    return _detail(session, clock, policy, proposal_id)


@router.post(
    "/{proposal_id}/dispatch-simulated", response_model=TransferDetail, dependencies=[DemoActions]
)
def dispatch(
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    body: EmptyBody | None = None,
) -> TransferDetail:
    svc.dispatch_transfer(session, clock, policy, proposal_id)
    return _detail(session, clock, policy, proposal_id)


@router.post(
    "/{proposal_id}/receive-simulated", response_model=TransferDetail, dependencies=[DemoActions]
)
def receive(
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    body: EmptyBody | None = None,
) -> TransferDetail:
    svc.receive_transfer(session, clock, policy, proposal_id)
    return _detail(session, clock, policy, proposal_id)
