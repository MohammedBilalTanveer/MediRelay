"""AI Copilot (API_CONTRACT 3.15). Read-only: no route here can mutate demo data."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.client_identity import request_client_ip
from app.api.deps import (
    ApiAccess,
    ClockDep,
    DbSession,
    PolicyDep,
    accessible_facility_ids,
    require_permission,
)
from app.api.rate_limit import app_rate_limiter
from app.core.config import Settings
from app.core.errors import PermissionDeniedError, RateLimitedError
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse, AssistantStatus
from app.services.assistant import service

router = APIRouter(
    prefix="/assistant",
    tags=["assistant"],
    dependencies=[require_permission("dashboard.read_network")],
)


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
    limiter = app_rate_limiter(request, "assistant_rate_limiter")
    if not limiter.allow(request_client_ip(request)):
        raise RateLimitedError(
            "Too many assistant requests; try again in a few minutes.",
            details={
                "limit": limiter.max_requests,
                "window_seconds": int(limiter.window_seconds),
            },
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
