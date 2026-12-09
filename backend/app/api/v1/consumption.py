"""Consumption trend for one medicine (API_CONTRACT §3.3a, D-058)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import (
    ApiAccess,
    ClockDep,
    DbSession,
    PolicyDep,
    accessible_facility_ids,
    ensure_facility_access,
    require_permission,
)
from app.core.errors import NotFoundError
from app.schemas.consumption import ConsumptionTrend, WindowDays
from app.services.consumption import consumption_trend, scoped_facility_ids
from app.services.refs import load_refs

router = APIRouter(
    prefix="/consumption",
    tags=["consumption"],
    dependencies=[require_permission("dashboard.read_network")],
)


@router.get("/trend", response_model=ConsumptionTrend)
def get_consumption_trend(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
    medicine_id: uuid.UUID,
    facility_id: uuid.UUID | None = None,
    region: Annotated[str | None, Query(max_length=80)] = None,
    window_days: WindowDays = 30,
) -> ConsumptionTrend:
    facilities, medicines = load_refs(session)
    if medicine_id not in medicines:
        raise NotFoundError("Medicine not found.")
    if facility_id is not None and facility_id not in facilities:
        raise NotFoundError("Facility not found.")
    scope = scoped_facility_ids(session, facility_id, region)
    allowed_facility_ids = accessible_facility_ids(session, access)
    if facility_id is not None:
        ensure_facility_access(facility_id, allowed_facility_ids)
    if allowed_facility_ids is not None:
        scope = [facility_id for facility_id in scope if facility_id in allowed_facility_ids]
    return consumption_trend(
        session, clock.today(), policy, medicines[medicine_id], scope, window_days
    )
