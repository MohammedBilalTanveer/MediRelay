"""Transfers (API_CONTRACT §3.11): proposals and simulated workflow actions (D-070)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter
from fastapi import status as http_status
from sqlalchemy import or_, select

from app.algorithms.enums import TransferStatus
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
from app.core.actors import ActorContext
from app.core.errors import NotFoundError, PermissionDeniedError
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

router = APIRouter(
    prefix="/transfers",
    tags=["transfers"],
    dependencies=[require_permission("transfer.proposal.read")],
)


def _actor(access: ApiAccess) -> ActorContext:
    if access is None:
        raise PermissionDeniedError("An authenticated account is required.")
    return access.actor


def _detail(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    proposal_id: uuid.UUID,
    allowed_facility_ids: frozenset[uuid.UUID] | None,
) -> TransferDetail:
    proposal = session.get(TransferProposal, proposal_id)
    if proposal is None:
        raise NotFoundError("Transfer proposal not found.")
    ensure_facility_access(proposal.donor_facility_id, allowed_facility_ids)
    ensure_facility_access(proposal.recipient_facility_id, allowed_facility_ids)
    facilities, medicines = load_refs(session)
    return svc.transfer_detail(session, clock, policy, proposal_id, facilities, medicines)


@router.post(
    "",
    response_model=TransferDetail,
    status_code=http_status.HTTP_201_CREATED,
    dependencies=[DemoActions, require_permission("transfer.proposal.create")],
)
def create_transfer(
    body: TransferCreate,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> TransferDetail:
    """Validate on live data (T2) and store a `proposed` transfer; nothing is reserved."""
    allowed_facility_ids = accessible_facility_ids(session, access)
    ensure_facility_access(body.donor_facility_id, allowed_facility_ids)
    ensure_facility_access(body.recipient_facility_id, allowed_facility_ids)
    proposal_id = svc.create_transfer(session, clock, policy, body, _actor(access))
    return _detail(session, clock, policy, proposal_id, allowed_facility_ids)


@router.get("", response_model=Page[TransferSummary])
def list_transfers(
    session: DbSession,
    paging: PageDep,
    access: ApiAccess,
    status: TransferStatus | None = None,
    facility_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
) -> Page[TransferSummary]:
    allowed_facility_ids = accessible_facility_ids(session, access)
    stmt = select(TransferProposal)
    if status is not None:
        stmt = stmt.where(TransferProposal.status == status.value)
    if facility_id is not None:
        ensure_facility_access(facility_id, allowed_facility_ids)
        stmt = stmt.where(
            or_(
                TransferProposal.donor_facility_id == facility_id,
                TransferProposal.recipient_facility_id == facility_id,
            )
        )
    if allowed_facility_ids is not None:
        stmt = stmt.where(
            TransferProposal.donor_facility_id.in_(allowed_facility_ids),
            TransferProposal.recipient_facility_id.in_(allowed_facility_ids),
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
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> TransferDetail:
    return _detail(
        session,
        clock,
        policy,
        proposal_id,
        accessible_facility_ids(session, access),
    )


@router.post(
    "/{proposal_id}/approve",
    response_model=TransferDetail,
    dependencies=[DemoActions, require_permission("transfer.proposal.approve")],
)
def approve(
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
    body: CommentBody | None = None,
) -> TransferDetail:
    allowed_facility_ids = accessible_facility_ids(session, access)
    _detail(session, clock, policy, proposal_id, allowed_facility_ids)
    svc.approve_transfer(
        session,
        clock,
        policy,
        proposal_id,
        body.comment if body else None,
        _actor(access),
    )
    return _detail(session, clock, policy, proposal_id, allowed_facility_ids)


@router.post(
    "/{proposal_id}/reject",
    response_model=TransferDetail,
    dependencies=[DemoActions, require_permission("transfer.proposal.reject")],
)
def reject(
    proposal_id: uuid.UUID,
    body: ReasonBody,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> TransferDetail:
    allowed_facility_ids = accessible_facility_ids(session, access)
    _detail(session, clock, policy, proposal_id, allowed_facility_ids)
    svc.reject_transfer(session, clock, policy, proposal_id, body.reason, _actor(access))
    return _detail(session, clock, policy, proposal_id, allowed_facility_ids)


@router.post(
    "/{proposal_id}/cancel",
    response_model=TransferDetail,
    dependencies=[DemoActions, require_permission("transfer.proposal.cancel")],
)
def cancel(
    proposal_id: uuid.UUID,
    body: ReasonBody,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> TransferDetail:
    allowed_facility_ids = accessible_facility_ids(session, access)
    _detail(session, clock, policy, proposal_id, allowed_facility_ids)
    svc.cancel_transfer(session, clock, policy, proposal_id, body.reason, _actor(access))
    return _detail(session, clock, policy, proposal_id, allowed_facility_ids)


@router.post(
    "/{proposal_id}/dispatch-simulated",
    response_model=TransferDetail,
    dependencies=[DemoActions, require_permission("transfer.dispatch")],
)
def dispatch(
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
    body: EmptyBody | None = None,
) -> TransferDetail:
    allowed_facility_ids = accessible_facility_ids(session, access)
    _detail(session, clock, policy, proposal_id, allowed_facility_ids)
    svc.dispatch_transfer(session, clock, policy, proposal_id, _actor(access))
    return _detail(session, clock, policy, proposal_id, allowed_facility_ids)


@router.post(
    "/{proposal_id}/receive-simulated",
    response_model=TransferDetail,
    dependencies=[DemoActions, require_permission("transfer.receive")],
)
def receive(
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
    body: EmptyBody | None = None,
) -> TransferDetail:
    allowed_facility_ids = accessible_facility_ids(session, access)
    _detail(session, clock, policy, proposal_id, allowed_facility_ids)
    svc.receive_transfer(session, clock, policy, proposal_id, _actor(access))
    return _detail(session, clock, policy, proposal_id, allowed_facility_ids)
