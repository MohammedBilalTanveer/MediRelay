"""`POST /auth/login`, `GET /auth/me` (API_CONTRACT §3.2)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from starlette.requests import Request

from app.algorithms.enums import Role
from app.api.deps import (
    ClockDep,
    CurrentUserDep,
    DbSession,
    get_login_limiter,
    get_token_service,
)
from app.core.errors import NotFoundError, RateLimitedError, UnauthenticatedError
from app.core.permissions import ROLE_PERMISSIONS
from app.core.security import (
    LoginRateLimiter,
    TokenService,
    burn_password_check,
    verify_password,
)
from app.models import User
from app.schemas.auth import CurrentUserResponse, LoginRequest, LoginResponse
from app.services.refs import facility_ref

router = APIRouter(prefix="/auth", tags=["auth"])

_INVALID = "Email or password is incorrect."


def _user_response(user: User) -> CurrentUserResponse:
    role = Role(user.role.code)
    return CurrentUserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=role,
        facility=facility_ref(user.facility) if user.facility is not None else None,
        permissions=sorted(p.value for p in ROLE_PERMISSIONS[role]),
    )


@router.post("/login", response_model=LoginResponse)
def login(
    body: LoginRequest,
    request: Request,
    session: DbSession,
    clock: ClockDep,
    tokens: Annotated[TokenService, Depends(get_token_service)],
    limiter: Annotated[LoginRateLimiter, Depends(get_login_limiter)],
) -> LoginResponse:
    email = body.email.strip().lower()
    client = request.client.host if request.client is not None else "unknown"
    key = f"{email}|{client}"
    if limiter.is_blocked(key):
        raise RateLimitedError("Too many failed sign-in attempts. Try again in a few minutes.")

    user = session.scalar(
        select(User).where(func.lower(User.email) == email, User.is_active.is_(True))
    )
    if user is None:
        burn_password_check(body.password)
        limiter.record_failure(key)
        raise UnauthenticatedError(_INVALID, code="INVALID_CREDENTIALS")
    if not verify_password(user.password_hash, body.password):
        limiter.record_failure(key)
        raise UnauthenticatedError(_INVALID, code="INVALID_CREDENTIALS")

    limiter.reset(key)
    token, expires_at = tokens.issue(user.id, user.role.code, clock.now())
    return LoginResponse(access_token=token, expires_at=expires_at, user=_user_response(user))


@router.get("/me", response_model=CurrentUserResponse)
def me(current: CurrentUserDep, session: DbSession) -> CurrentUserResponse:
    user = session.get(User, current.id)
    if user is None:  # pragma: no cover - get_current_user just loaded it
        raise NotFoundError("User not found.")
    return _user_response(user)
