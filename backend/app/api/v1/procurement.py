"""Procurement recommendations (API_CONTRACT §3.12). Numbers come from the pure PR1-PR10 engine."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.algorithms.enums import AlgorithmVersion, ProcurementRecommendationStatus
from app.api.deps import ClockDep, DbSession, PolicyDep
from app.api.pagination import PageDep
from app.schemas.procurement import ProcurementRecommendationPage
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
) -> ProcurementRecommendationPage:
    """Every (facility, medicine) pair in scope; orders first, soonest projected stockout first."""
    as_of = clock.today()
    facilities, medicines = load_refs(session)
    rows, warnings = procurement_rows(
        session,
        as_of,
        policy,
        facilities,
        medicines,
        facility_ids=[facility_id] if facility_id else None,
        medicine_ids=[medicine_id] if medicine_id else None,
        recommendation_status=recommendation_status,
    )
    return ProcurementRecommendationPage(
        items=rows[paging.offset : paging.offset + paging.page_size],
        total=len(rows),
        page=paging.page,
        page_size=paging.page_size,
        meta=analytics_meta(as_of, AlgorithmVersion.PROCUREMENT, policy, warnings=warnings),
    )
