"""Demo data reset (API_CONTRACT §3.17, D-049)."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.algorithms.enums import ActorType
from app.api.deps import ApiAccess, ClockDep, DbSession, DemoActions, PolicyDep, require_permission
from app.core.config import Settings
from app.core.demo import DemoActionsDisabledError
from app.schemas.workflow import ResetBody, ResetResponse
from app.seed.loader import load_seed
from app.services.audit import write_audit
from app.services.locking import write_transaction

router = APIRouter(prefix="/demo", tags=["demo"])


@router.post(
    "/reset",
    response_model=ResetResponse,
    dependencies=[DemoActions, require_permission("demo.reset")],
)
def reset_demo_data(
    body: ResetBody,
    request: Request,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> ResetResponse:
    """Delete every demo row and re-run the deterministic seed in one transaction."""
    settings: Settings = request.app.state.settings
    if settings.is_production:
        raise DemoActionsDisabledError("Demo reset is disabled when APP_ENV=production.")
    if access is None:
        raise DemoActionsDisabledError("An authenticated administrator is required.")
    business_date = clock.today()
    reset_at = clock.now()
    with write_transaction(session, policy):
        summary = load_seed(session, business_date, commit=False)
        write_audit(
            session,
            clock,
            action="DEMO_DATA_RESET",
            entity_type="system",
            entity_id=None,
            before=None,
            after={"business_date": business_date.isoformat(), "counts": dict(summary.counts)},
            reason="Demo data reset to the deterministic seed.",
            actor=access.actor,
            actor_type=ActorType.DEMO_OPERATOR,
        )
    return ResetResponse(
        reset_at=reset_at,
        business_date=business_date,
        message="Demo data was reset to the deterministic synthetic seed.",
    )
