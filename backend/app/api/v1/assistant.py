"""AI Copilot (API_CONTRACT 3.15). Read-only: no route here can mutate demo data."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.deps import (
    ApiAccess,
    ClockDep,
    DbSession,
    PolicyDep,
    accessible_facility_ids,
    require_permission,
)
from app.api.rate_limit import SlidingWindowRateLimiter
from app.core.config import Settings
from app.core.errors import PermissionDeniedError, RateLimitedError
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse, AssistantStatus
from app.services.assistant import service

router = APIRouter(
    prefix="/assistant",
    tags=["assistant"],
    dependencies=[require_permission("dashboard.read_network")],
)


def _limiter(request: Request) -> SlidingWindowRateLimiter:
    limiter = getattr(request.app.state, "assistant_rate_limiter", None)
    if limiter is None:
        limiter = SlidingWindowRateLimiter()
        request.app.state.assistant_rate_limiter = limiter
    assert isinstance(limiter, SlidingWindowRateLimiter)  # noqa: S101
    return limiter


@router.get("/status", response_model=AssistantStatus)
def assistant_status(request: Request) -> AssistantStatus:
    settings: Settings = request.app.state.settings
    return service.get_status(settings)


@router.post("/chat", response_model=AssistantChatResponse)
def assistant_chat(
    body: AssistantChatRequest,
    request: Request,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> AssistantChatResponse:
    client_ip = request.client.host if request.client else "unknown"
    if not _limiter(request).allow(client_ip):
        raise RateLimitedError(
            "Too many assistant requests; try again in a few minutes.",
            details={"limit": 20, "window_seconds": 300},
        )
    settings: Settings = request.app.state.settings
    factory = getattr(request.app.state, "assistant_client_factory", None)
    if access is None:
        raise PermissionDeniedError("An authenticated account is required.")
    allowed_facility_ids = accessible_facility_ids(session, access)
    return service.chat(
        session,
        clock,
        policy,
        settings,
        body,
        client_factory=factory,
        facility_ids=allowed_facility_ids,
    )
