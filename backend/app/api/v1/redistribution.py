"""Redistribution options (API_CONTRACT §3.10). All numbers come from the pure R1-R8 engine."""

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
from app.schemas.redistribution import (
    OptimiseRequest,
    RecipientOptions,
    RedistributionOptions,
    StrategyComparison,
)
from app.services import redistribution

router = APIRouter(
    prefix="/redistribution",
    tags=["redistribution"],
    dependencies=[require_permission("redistribution.recommend")],
)

Horizon = Annotated[int | None, Query(ge=7, le=90)]


@router.get("/options", response_model=RedistributionOptions)
def get_options(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
    recipient_facility_id: uuid.UUID,
    medicine_id: uuid.UUID,
    horizon_days: Horizon = None,
) -> RedistributionOptions:
    """Donor candidates for one recipient and medicine, in R7 order (rejected ones last)."""
    facility_ids = accessible_facility_ids(session, access)
    ensure_facility_access(recipient_facility_id, facility_ids)
    return redistribution.redistribution_options(
        session,
        clock.today(),
        policy,
        recipient_facility_id,
        medicine_id,
        horizon_days,
        facility_ids=facility_ids,
    )


@router.get("/recipient-options", response_model=RecipientOptions)
def get_recipient_options(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
    batch_id: uuid.UUID,
    horizon_days: Horizon = None,
) -> RecipientOptions:
    """Where one at-risk batch could go (R8)."""
    facility_ids = accessible_facility_ids(session, access)
    return redistribution.recipient_options(
        session,
        clock.today(),
        policy,
        batch_id,
        horizon_days,
        facility_ids=facility_ids,
    )


@router.post("/optimise", response_model=StrategyComparison)
def optimise(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    body: OptimiseRequest,
    access: ApiAccess,
) -> StrategyComparison:
    """Compare four deterministic baseline plans. Read-only: POST only because of the body."""
    facility_ids = accessible_facility_ids(session, access)
    ensure_facility_access(body.recipient_facility_id, facility_ids)
    return redistribution.strategy_comparison(
        session,
        clock.today(),
        policy,
        body.recipient_facility_id,
        body.medicine_id,
        body.horizon_days,
        facility_ids=facility_ids,
    )
