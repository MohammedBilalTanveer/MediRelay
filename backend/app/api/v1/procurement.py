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
from app.api.deps import ClockDep, DbSession, DemoActions, PolicyDep
from app.api.pagination import PageDep, count_rows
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

router = APIRouter(prefix="/procurement", tags=["procurement"])


@router.get("/recommendations", response_model=ProcurementRecommendationPage)
def list_recommendations(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    paging: PageDep,
    facility_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
    recommendation_status: ProcurementRecommendationStatus | None = None,
    supplier: Annotated[str | None, Query(max_length=100)] = None,
    region: Annotated[str | None, Query(max_length=80)] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
) -> ProcurementRecommendationPage:
    """Every (facility, medicine) pair in scope; orders first, soonest projected stockout first."""
    as_of = clock.today()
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
        facility_ids=[facility_id] if facility_id else None,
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


def _detail(session: DbSession, proposal_id: uuid.UUID) -> ProcurementProposalOut:
    facilities, medicines = load_refs(session)
    return wf.proposal_detail(session, proposal_id, facilities, medicines)


@router.post(
    "/proposals",
    response_model=ProcurementProposalOut,
    status_code=http_status.HTTP_201_CREATED,
    dependencies=[DemoActions],
)
def create_proposal(
    body: ProcurementCreate, session: DbSession, clock: ClockDep, policy: PolicyDep
) -> ProcurementProposalOut:
    """Store a `proposed` request with the current engine recommendation as evidence (PW2)."""
    facilities, medicines = load_refs(session)
    pid = wf.create_proposal(session, clock, policy, body, facilities, medicines)
    return wf.proposal_detail(session, pid, facilities, medicines)


@router.get("/proposals", response_model=Page[ProcurementProposalOut])
def list_proposals(
    session: DbSession,
    paging: PageDep,
    status: ProcurementStatus | None = None,
    facility_id: uuid.UUID | None = None,
) -> Page[ProcurementProposalOut]:
    stmt = select(ProcurementProposal)
    if status is not None:
        stmt = stmt.where(ProcurementProposal.status == status.value)
    if facility_id is not None:
        stmt = stmt.where(ProcurementProposal.facility_id == facility_id)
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
def get_proposal(proposal_id: uuid.UUID, session: DbSession) -> ProcurementProposalOut:
    return _detail(session, proposal_id)


@router.post(
    "/{proposal_id}/approve", response_model=ProcurementProposalOut, dependencies=[DemoActions]
)
def approve(
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    body: CommentBody | None = None,
) -> ProcurementProposalOut:
    wf.approve(session, clock, policy, proposal_id, body.comment if body else None)
    return _detail(session, proposal_id)


@router.post(
    "/{proposal_id}/reject", response_model=ProcurementProposalOut, dependencies=[DemoActions]
)
def reject(
    proposal_id: uuid.UUID, body: ReasonBody, session: DbSession, clock: ClockDep, policy: PolicyDep
) -> ProcurementProposalOut:
    wf.reject(session, clock, policy, proposal_id, body.reason)
    return _detail(session, proposal_id)


@router.post(
    "/{proposal_id}/cancel", response_model=ProcurementProposalOut, dependencies=[DemoActions]
)
def cancel(
    proposal_id: uuid.UUID, body: ReasonBody, session: DbSession, clock: ClockDep, policy: PolicyDep
) -> ProcurementProposalOut:
    wf.cancel(session, clock, policy, proposal_id, body.reason)
    return _detail(session, proposal_id)


@router.post(
    "/{proposal_id}/order-simulated",
    response_model=ProcurementProposalOut,
    dependencies=[DemoActions],
)
def order_simulated(
    proposal_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    body: EmptyBody | None = None,
) -> ProcurementProposalOut:
    wf.order_simulated(session, clock, policy, proposal_id)
    return _detail(session, proposal_id)


@router.post(
    "/{proposal_id}/receive-simulated",
    response_model=ProcurementProposalOut,
    dependencies=[DemoActions],
)
def receive_simulated(
    proposal_id: uuid.UUID,
    body: ProcurementReceive,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
) -> ProcurementProposalOut:
    wf.receive_simulated(session, clock, policy, proposal_id, body)
    return _detail(session, proposal_id)
