"""Shared request dependencies: DB session, clock, policy and authentication."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request
from fastapi.params import Depends as DependsParam
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.types import Policy
from app.core.clock import Clock, get_clock
from app.core.demo import require_demo_actions
from app.core.errors import (
    AuthenticationRequiredError,
    FacilityScopeError,
    PermissionDeniedError,
)
from app.core.permissions import ROLE_PERMISSIONS
from app.core.policy import get_policy
from app.core.sessions import secure_hash
from app.db.session import get_db
from app.models.identity import Role, User, UserRoleAssignment
from app.models.identity import Session as SessionModel
from app.models.reference import Facility

DbSession = Annotated[Session, Depends(get_db)]
ClockDep = Annotated[Clock, Depends(get_clock)]
PolicyDep = Annotated[Policy, Depends(get_policy)]
# Add to every state-changing route: 403 DEMO_ACTIONS_DISABLED unless APP_MODE=demo.
DemoActions = Depends(require_demo_actions)


@dataclass(frozen=True, slots=True)
class AuthenticatedContext:
    user: User
    session: SessionModel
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
    if user is None or user.status != "active":
        raise AuthenticationRequiredError("The account is not active.")
    record.last_seen_at = now
    record.idle_expires_at = now + timedelta(minutes=settings.session_idle_timeout_minutes)
    db.commit()

    assignments = list(
        db.scalars(
            select(UserRoleAssignment).where(
                UserRoleAssignment.user_id == user.id,
                UserRoleAssignment.revoked_at.is_(None),
            )
        )
    )
    roles: set[str] = set()
    permissions: set[str] = set()
    organization_ids: set[uuid.UUID] = set()
    facility_ids: set[uuid.UUID] = set()
    for assignment in assignments:
        role = db.get(Role, assignment.role_id)
        if role is not None:
            roles.add(role.code)
            permissions.update(ROLE_PERMISSIONS.get(role.code, ()))
        if assignment.organization_id is not None:
            organization_ids.add(assignment.organization_id)
        if assignment.facility_id is not None:
            facility_ids.add(assignment.facility_id)
    from app.models.identity import UserFacilityMembership

    memberships = list(
        db.scalars(
            select(UserFacilityMembership).where(
                UserFacilityMembership.user_id == user.id,
                UserFacilityMembership.status == "active",
            )
        )
    )
    for membership in memberships:
        organization_ids.add(membership.organization_id)
        facility_ids.add(membership.facility_id)
    return AuthenticatedContext(
        user=user,
        session=record,
        permissions=frozenset(permissions),
        roles=frozenset(roles),
        organization_ids=frozenset(organization_ids),
        facility_ids=frozenset(facility_ids),
    )


def get_authenticated_context(
    request: Request,
    db: DbSession,
) -> AuthenticatedContext:
    return _current_session_context(request, db)


AuthenticatedContextDep = Annotated[
    AuthenticatedContext,
    Depends(get_authenticated_context),
]


def require_api_access(request: Request) -> AuthenticatedContext | None:
    settings = request.app.state.settings
    if settings.app_data_mode == "synthetic":
        return None
    database = request.app.state.database
    try:
        with database.session() as db:
            return _current_session_context(request, db)
    except AttributeError:
        raise AuthenticationRequiredError("Authentication is required.") from None


ApiAccess = Annotated[AuthenticatedContext | None, Depends(require_api_access)]


def require_permission(permission: str) -> DependsParam:
    """Require one permission for live data while preserving the synthetic demo boundary."""

    def check_permission(context: ApiAccess) -> None:
        if context is not None and permission not in context.permissions:
            raise PermissionDeniedError("This account lacks the required permission.")

    return DependsParam(check_permission)


def accessible_facility_ids(
    db: Session,
    context: AuthenticatedContext | None,
) -> frozenset[uuid.UUID] | None:
    """Return scoped facilities, or None for synthetic data/system-wide administrators."""
    if context is None or "system_admin" in context.roles:
        return None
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
