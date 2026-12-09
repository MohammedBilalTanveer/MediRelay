"""Batch expiry risk (API_CONTRACT §3.8). Numbers come from the pure E1-E6 engine."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.algorithms.enums import (
    AlgorithmVersion,
    DataQualityStatus,
    ExpiryAssessmentStatus,
    ExpiryRiskLevel,
)
from app.algorithms.expiry import ALLOWED_WINDOWS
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
from app.core.errors import BusinessValidationError
from app.schemas.dashboard import ExpiryRiskPage
from app.services.expiry import expiry_rows
from app.services.forecasting import analytics_meta
from app.services.refs import load_refs

router = APIRouter(
    prefix="/expiry",
    tags=["expiry"],
    dependencies=[require_permission("expiry.read")],
)


@router.get("/risks", response_model=ExpiryRiskPage)
def list_expiry_risks(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    paging: PageDep,
    access: ApiAccess,
    facility_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
    window_days: Annotated[int, Query(ge=1, le=365)] = 90,
    risk_level: ExpiryRiskLevel | None = None,
    assessment_status: ExpiryAssessmentStatus | None = None,
    data_quality_status: DataQualityStatus | None = None,
) -> ExpiryRiskPage:
    """Listed batches (E1), riskiest first: high, medium, expired, low, unknown, blocked."""
    if window_days not in ALLOWED_WINDOWS:
        raise BusinessValidationError(
            f"window_days must be one of {', '.join(map(str, ALLOWED_WINDOWS))}.",
            code="VALIDATION_ERROR",
            details={"field": "window_days", "allowed": list(ALLOWED_WINDOWS)},
        )
    as_of = clock.today()
    allowed_facility_ids = accessible_facility_ids(session, access)
    if facility_id is not None:
        ensure_facility_access(facility_id, allowed_facility_ids)
    facilities, medicines = load_refs(session)
    rows, warnings = expiry_rows(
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
        window_days=window_days,
    )
    if risk_level is not None:
        rows = [r for r in rows if r.risk_level is risk_level]
    if assessment_status is not None:
        rows = [r for r in rows if r.assessment_status is assessment_status]
    if data_quality_status is not None:
        rows = [r for r in rows if r.data_quality_status is data_quality_status]
    return ExpiryRiskPage(
        items=rows[paging.offset : paging.offset + paging.page_size],
        total=len(rows),
        page=paging.page,
        page_size=paging.page_size,
        meta=analytics_meta(as_of, AlgorithmVersion.EXPIRY, policy, warnings=warnings),
    )
