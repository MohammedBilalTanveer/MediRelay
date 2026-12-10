"""Shared request dependencies: DB session, clock, policy and authentication."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request
from fastapi.params import Depends as DependsParam
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.types import Policy
from app.core.actors import ActorContext
from app.core.clock import Clock, get_clock
from app.core.csrf import validate_csrf
from app.core.demo import require_demo_actions
from app.core.errors import (
    AuthenticationRequiredError,
    FacilityScopeError,
    PermissionDeniedError,
)
from app.core.permissions import SYSTEM_ADMIN_ROLE
from app.core.policy import get_policy
from app.core.sessions import secure_hash
from app.db.session import get_db
from app.models.identity import AccountStatus, User
from app.models.identity import Session as SessionModel
from app.models.reference import Facility
from app.services.auth import effective_access

logger = logging.getLogger("medirelay.authz")
SESSION_TOUCH_INTERVAL_SECONDS = 60

DbSession = Annotated[Session, Depends(get_db)]
ClockDep = Annotated[Clock, Depends(get_clock)]
PolicyDep = Annotated[Policy, Depends(get_policy)]
# Add to every state-changing route: 403 DEMO_ACTIONS_DISABLED unless APP_MODE=demo.
DemoActions = Depends(require_demo_actions)


@dataclass(frozen=True, slots=True)
class AuthenticatedContext:
    user: User
    session: SessionModel
    actor: ActorContext
    permissions: frozenset[str]
    roles: frozenset[str]
    organization_ids: frozenset[uuid.UUID]
    facility_ids: frozenset[uuid.UUID]


def _current_session_context(request: Request, db: DbSession) -> AuthenticatedContext:
    settings = request.app.state.settings
    raw = request.cookies.get(settings.session_cookie_name)
    if not raw:
        raise AuthenticationRequiredError("Authentication is required.")
    hashed = secure_hash(raw)
    record = db.scalar(
        select(SessionModel).where(
            SessionModel.hashed_session_id == hashed,
            SessionModel.revoked_at.is_(None),
        )
    )
    if record is None:
        raise AuthenticationRequiredError("The session is invalid or revoked.")
    now = datetime.now(UTC)
    if record.idle_expires_at <= now or record.absolute_expires_at <= now:
        record.revoked_at = now
        db.commit()
        raise AuthenticationRequiredError("The session has expired.")
    user = db.get(User, record.user_id)
    if user is None or user.status != AccountStatus.ACTIVE:
        raise AuthenticationRequiredError("The account is not active.")
    if record.last_seen_at <= now - timedelta(seconds=SESSION_TOUCH_INTERVAL_SECONDS):
        record.last_seen_at = now
        record.idle_expires_at = now + timedelta(minutes=settings.session_idle_timeout_minutes)
        db.commit()

    organization_ids, facility_ids, role_codes, permissions = effective_access(db, user)
    roles = frozenset(role_codes)
    actor = ActorContext(
        user_id=user.id,
        display_name=user.display_name,
        role_code=role_codes[0] if role_codes else "unassigned",
        organization_ids=frozenset(organization_ids),
        facility_ids=frozenset(facility_ids),
    )
    return AuthenticatedContext(
        user=user,
        session=record,
        actor=actor,
        permissions=frozenset(permissions),
        roles=roles,
        organization_ids=frozenset(organization_ids),
        facility_ids=frozenset(facility_ids),
    )


def get_authenticated_context(
    request: Request,
    db: DbSession,
) -> AuthenticatedContext:
    return _current_session_context(request, db)


def require_session_cookie(request: Request) -> None:
    settings = request.app.state.settings
    if not request.cookies.get(settings.session_cookie_name):
        raise AuthenticationRequiredError("Authentication is required.")


AuthenticatedContextDep = Annotated[
    AuthenticatedContext,
    Depends(get_authenticated_context),
]


def require_api_access(request: Request, db: DbSession) -> AuthenticatedContext | None:
    if request.url.path == "/api/v1/meta":
        return None
    settings = request.app.state.settings
    context = _current_session_context(request, db)
    validate_csrf(request, settings, context.session)
    if context.user.must_change_password:
        raise PermissionDeniedError("Change the temporary password before accessing operations.")
    return context


ApiAccess = Annotated[AuthenticatedContext | None, Depends(require_api_access)]


def require_signed_in(context: ApiAccess) -> AuthenticatedContext:
    """The authenticated context for an operational route.

    `require_api_access` returns None only for the public metadata endpoint, so operational
    routes depend on this instead of repeating a None check. FastAPI caches the underlying
    dependency per request, so the session is resolved once.
    """
    if context is None:
        raise PermissionDeniedError("An authenticated account is required.")
    return context


SignedInAccess = Annotated[AuthenticatedContext, Depends(require_signed_in)]


def require_permission(permission: str) -> DependsParam:
    """Require one permission for the authenticated request."""

    def check_permission(context: ApiAccess, request: Request) -> None:
        if context is None or permission not in context.permissions:
            logger.warning(
                "authorization_denied user_id=%s roles=%s permission=%s path=%s",
                context.user.id if context is not None else "anonymous",
                ",".join(sorted(context.roles)) if context is not None else "none",
                permission,
                request.url.path,
            )
            raise PermissionDeniedError("This account lacks the required permission.")

    return DependsParam(check_permission)


def accessible_facility_ids(
    db: Session,
    context: AuthenticatedContext | None,
) -> frozenset[uuid.UUID] | None:
    """Return scoped facilities, or None for a system-wide administrator."""
    if context is not None and SYSTEM_ADMIN_ROLE in context.roles:
        return None
    if context is None:
        return frozenset()
    facility_ids = set(context.facility_ids)
    if context.organization_ids:
        facility_ids.update(
            db.scalars(
                select(Facility.id).where(Facility.organization_id.in_(context.organization_ids))
            )
        )
    return frozenset(facility_ids)


def ensure_facility_access(
    facility_id: uuid.UUID,
    allowed_facility_ids: frozenset[uuid.UUID] | None,
) -> None:
    if allowed_facility_ids is not None and facility_id not in allowed_facility_ids:
        raise FacilityScopeError("This account cannot access the requested facility.")
