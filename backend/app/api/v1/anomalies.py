"""Demand anomalies (API_CONTRACT §3.9, DOMAIN_RULES §20)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.deps import (
    ApiAccess,
    ClockDep,
    DbSession,
    PolicyDep,
    accessible_facility_ids,
    ensure_facility_access,
    require_permission,
)
from app.api.pagination import PageDep
from app.schemas.insights import AnomalyPage
from app.services.insights import anomaly_page
from app.services.refs import load_refs

router = APIRouter(
    prefix="/anomalies",
    tags=["anomalies"],
    dependencies=[require_permission("forecast.read")],
)


@router.get("", response_model=AnomalyPage)
def list_anomalies(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    paging: PageDep,
    access: ApiAccess,
    facility_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
) -> AnomalyPage:
    """Flagged consumption days in the last 30 days, newest first (A5)."""
    allowed_facility_ids = accessible_facility_ids(session, access)
    if facility_id is not None:
        ensure_facility_access(facility_id, allowed_facility_ids)
    facilities, medicines = load_refs(session)
    return anomaly_page(
        session,
        clock.today(),
        policy,
        facilities,
        medicines,
        paging,
        facility_ids=(
            [facility_id]
            if facility_id
            else list(allowed_facility_ids)
            if allowed_facility_ids is not None
            else None
        ),
        medicine_ids=[medicine_id] if medicine_id else None,
    )
