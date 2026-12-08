"""Network overview (API_CONTRACT §3.3).

Reports counts per risk class only; units are never summed across medicines (C8).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import ClockDep, DbSession, PolicyDep
from app.schemas.consumption import WindowDays
from app.schemas.dashboard import DashboardSummary
from app.services.dashboard import build_dashboard_summary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    facility_id: uuid.UUID | None = None,
    region: Annotated[str | None, Query(max_length=80)] = None,
    window_days: WindowDays = 30,
) -> DashboardSummary:
    return build_dashboard_summary(
        session,
        clock.today(),
        policy,
        facility_id=facility_id,
        region=region,
        window_days=window_days,
    )
