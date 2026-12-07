"""Shared request dependencies: DB session, clock, policy and the authenticated user."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.algorithms.enums import Role
from app.algorithms.types import Policy
from app.core.clock import Clock, get_clock
from app.core.errors import UnauthenticatedError
from app.core.permissions import CurrentUser
from app.core.policy import get_policy
from app.core.security import LoginRateLimiter, TokenService
from app.db.session import get_db
from app.models import User

_bearer = HTTPBearer(auto_error=False)


def get_token_service(request: Request) -> TokenService:
    service: TokenService = request.app.state.token_service
    return service


def get_login_limiter(request: Request) -> LoginRateLimiter:
    limiter: LoginRateLimiter = request.app.state.login_limiter
    return limiter


DbSession = Annotated[Session, Depends(get_db)]
ClockDep = Annotated[Clock, Depends(get_clock)]
PolicyDep = Annotated[Policy, Depends(get_policy)]


def get_current_user(
    session: DbSession,
    tokens: Annotated[TokenService, Depends(get_token_service)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> CurrentUser:
    """Verify the bearer token and re-load the user; inactive or deleted users are rejected."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthenticatedError("Authentication required.")
    claims = tokens.verify(credentials.credentials)
    user = session.scalar(select(User).where(User.id == claims.user_id, User.is_active.is_(True)))
    if user is None:
        raise UnauthenticatedError("Authentication required.")
    return CurrentUser(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=Role(user.role.code),
        facility_id=user.facility_id,
    )


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
