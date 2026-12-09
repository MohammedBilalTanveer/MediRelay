"""Procurement recommendations (API_CONTRACT §3.12). Numbers come from the pure PR1-PR10 engine."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi import status as http_status
from sqlalchemy import select

from app.algorithms.enums import (
    AlgorithmVersion,
    ProcurementRecommendationStatus,
    ProcurementStatus,
)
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
from app.models import Facility, ProcurementProposal
from app.schemas.procurement import ProcurementRecommendationPage
from app.schemas.refs import Page
from app.schemas.workflow import (
    CommentBody,
    EmptyBody,
    ProcurementCreate,
    ProcurementProposalOut,
    ProcurementReceive,
    ReasonBody,
)
from app.services import procurement_workflow as wf
from app.services.forecasting import analytics_meta
from app.services.procurement import procurement_rows
from app.services.refs import load_refs

router = APIRouter(
    prefix="/procurement",
    tags=["procurement"],
    dependencies=[require_permission("procurement.recommendation.read")],
)


def _actor(access: ApiAccess) -> ActorContext:
    if access is None:
        raise PermissionDeniedError("An authenticated account is required.")
    return access.actor


@router.get("/recommendations", response_model=ProcurementRecommendationPage)
def list_recommendations(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    paging: PageDep,
    access: ApiAccess,
    facility_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
    recommendation_status: ProcurementRecommendationStatus | None = None,
    supplier: Annotated[str | None, Query(max_length=100)] = None,
    region: Annotated[str | None, Query(max_length=80)] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
) -> ProcurementRecommendationPage:
    """Every (facility, medicine) pair in scope; orders first, soonest projected stockout first."""
    as_of = clock.today()
    allowed_facility_ids = accessible_facility_ids(session, access)
    if facility_id is not None:
        ensure_facility_access(facility_id, allowed_facility_ids)
    facilities, medicines = load_refs(session)
    region_by_facility = (
        {
            facility_id: region
            for facility_id, region in session.execute(select(Facility.id, Facility.region))
        }
        if region or search
        else {}
    )
    rows, warnings = procurement_rows(
        session,
        as_of,
        policy,
        facilities,
        medicines,
        facility_ids=(
            [facility_id]
            if facility_id
            else list(allowed_facility_ids)
            if allowed_facility_ids is not None
            else None
        ),
        medicine_ids=[medicine_id] if medicine_id else None,
        recommendation_status=recommendation_status,
        supplier=supplier,
        region=region,
        search=search,
        facility_regions=region_by_facility,
    )
    return ProcurementRecommendationPage(
        items=rows[paging.offset : paging.offset + paging.page_size],
        total=len(rows),
        page=paging.page,
        page_size=paging.page_size,
        meta=analytics_meta(as_of, AlgorithmVersion.PROCUREMENT, policy, warnings=warnings),
    )


def _ensure_proposal_access(
    session: DbSession,
    proposal_id: uuid.UUID,
    allowed_facility_ids: frozenset[uuid.UUID] | None,
) -> None:
    proposal = session.get(ProcurementProposal, proposal_id)
    if proposal is None:
        raise NotFoundError("Procurement proposal not found.")
    ensure_facility_access(proposal.facility_id, allowed_facility_ids)


def _detail(
    session: DbSession,
    proposal_id: uuid.UUID,
    allowed_facility_ids: frozenset[uuid.UUID] | None,
) -> ProcurementProposalOut:
    _ensure_proposal_access(session, proposal_id, allowed_facility_ids)
    facilities, medicines = load_refs(session)
    return wf.proposal_detail(session, proposal_id, facilities, medicines)


@router.post(
    "/proposals",
    response_model=ProcurementProposalOut,
    status_code=http_status.HTTP_201_CREATED,
    dependencies=[DemoActions, require_permission("procurement.proposal.create")],
)
def create_proposal(
    body: ProcurementCreate,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> ProcurementProposalOut:
    """Store a `proposed` request with the current engine recommendation as evidence (PW2)."""
    allowed_facility_ids = accessible_facility_ids(session, access)
    ensure_facility_access(body.facility_id, allowed_facility_ids)
    facilities, medicines = load_refs(session)
    pid = wf.create_proposal(session, clock, policy, body, facilities, medicines, _actor(access))
    return _detail(session, pid, allowed_facility_ids)


@router.get("/proposals", response_model=Page[ProcurementProposalOut])
def list_proposals(
    session: DbSession,
    paging: PageDep,
    access: ApiAccess,
    status: ProcurementStatus | None = None,
    facility_id: uuid.UUID | None = None,
) -> Page[ProcurementProposalOut]:
    allowed_facility_ids = accessible_facility_ids(session, access)
    if facility_id is not None:
        ensure_facility_access(facility_id, allowed_facility_ids)
    stmt = select(ProcurementProposal)
    if status is not None:
        stmt = stmt.where(ProcurementProposal.status == status.value)
    if facility_id is not None:
        stmt = stmt.where(ProcurementProposal.facility_id == facility_id)
    if allowed_facility_ids is not None:
        stmt = stmt.where(ProcurementProposal.facility_id.in_(allowed_facility_ids))
    stmt = stmt.order_by(
        ProcurementProposal.created_at.desc(), ProcurementProposal.proposal_code.desc()
    )
    total = count_rows(session, stmt)
    facilities, medicines = load_refs(session)
    rows = list(session.scalars(stmt.offset(paging.offset).limit(paging.page_size)))
    return Page[ProcurementProposalOut](
        items=wf.proposal_rows(session, rows, facilities, medicines),
        total=total,
        page=paging.page,
        page_size=paging.page_size,
    )


@router.get("/proposals/{proposal_id}", response_model=ProcurementProposalOut)
def get_proposal(
    proposal_id: uuid.UUID,
    session: DbSession,
    access: ApiAccess,
) -> ProcurementProposalOut:
    return _detail(session, proposal_id, accessible_facility_ids(session, access))


@router.post(
    "/{proposal_id}/approve",
    response_model=ProcurementProposalOut,
    dependencies=[DemoActions, require_permission("procurement.proposal.approve")],
)
def approve(
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
    body: CommentBody | None = None,
) -> ProcurementProposalOut:
    allowed_facility_ids = accessible_facility_ids(session, access)
    _ensure_proposal_access(session, proposal_id, allowed_facility_ids)
    wf.approve(
        session,
        clock,
        policy,
        proposal_id,
        body.comment if body else None,
        _actor(access),
    )
    return _detail(session, proposal_id, allowed_facility_ids)


@router.post(
    "/{proposal_id}/reject",
    response_model=ProcurementProposalOut,
    dependencies=[DemoActions, require_permission("procurement.proposal.approve")],
)
def reject(
    proposal_id: uuid.UUID,
    body: ReasonBody,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> ProcurementProposalOut:
    allowed_facility_ids = accessible_facility_ids(session, access)
    _ensure_proposal_access(session, proposal_id, allowed_facility_ids)
    wf.reject(session, clock, policy, proposal_id, body.reason, _actor(access))
    return _detail(session, proposal_id, allowed_facility_ids)


@router.post(
    "/{proposal_id}/cancel",
    response_model=ProcurementProposalOut,
    dependencies=[DemoActions, require_permission("procurement.proposal.create")],
)
def cancel(
    proposal_id: uuid.UUID,
    body: ReasonBody,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> ProcurementProposalOut:
    allowed_facility_ids = accessible_facility_ids(session, access)
    _ensure_proposal_access(session, proposal_id, allowed_facility_ids)
    wf.cancel(session, clock, policy, proposal_id, body.reason, _actor(access))
    return _detail(session, proposal_id, allowed_facility_ids)


@router.post(
    "/{proposal_id}/order-simulated",
    response_model=ProcurementProposalOut,
    dependencies=[DemoActions, require_permission("procurement.order")],
)
def order_simulated(
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
    body: EmptyBody | None = None,
) -> ProcurementProposalOut:
    allowed_facility_ids = accessible_facility_ids(session, access)
    _ensure_proposal_access(session, proposal_id, allowed_facility_ids)
    wf.order_simulated(session, clock, policy, proposal_id, _actor(access))
    return _detail(session, proposal_id, allowed_facility_ids)


@router.post(
    "/{proposal_id}/receive-simulated",
    response_model=ProcurementProposalOut,
    dependencies=[DemoActions, require_permission("procurement.receive")],
)
def receive_simulated(
    proposal_id: uuid.UUID,
    body: ProcurementReceive,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> ProcurementProposalOut:
    allowed_facility_ids = accessible_facility_ids(session, access)
    _ensure_proposal_access(session, proposal_id, allowed_facility_ids)
    wf.receive_simulated(session, clock, policy, proposal_id, body, _actor(access))
    return _detail(session, proposal_id, allowed_facility_ids)
