"""Account lifecycle commands (API_CONTRACT §3.2a).

Every command locks the target user row, validates the transition, ends the target's sessions
where access changes, writes one audit record and commits once.
"""

from __future__ import annotations

import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.core.passwords import hash_password
from app.core.permissions import SYSTEM_ADMIN_ROLE
from app.models.identity import AccountStatus, MembershipStatus, Role, User, UserFacilityMembership
from app.models.reference import Facility
from app.services.admin_users.assignments import (
    guard_last_system_admin,
    lock_system_admin_role,
    membership_organization,
    replace_memberships,
    revoke_active_memberships,
    revoke_user_sessions,
    set_role,
)
from app.services.admin_users.scope import (
    active_assignment,
    audit_user_change,
    ensure_manageable,
    is_system_admin,
)

_ACTIVATABLE = frozenset({AccountStatus.PENDING_APPROVAL, AccountStatus.SUSPENDED})
_ADMIN_DISABLE_STATUSES = frozenset({AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED})
_TEMPORARY_PASSWORD_BYTES = 24


def activate_user(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    *,
    role_code: str,
    organization_id: uuid.UUID | None,
    facility_id: uuid.UUID | None,
    facility_ids: list[uuid.UUID],
    reason: str,
) -> User:
    user = ensure_manageable(session, actor, user_id)
    if user.status not in _ACTIVATABLE:
        raise ConflictError("Only pending or suspended accounts can be activated.")
    before = {"status": user.status}
    before_role, assigned_role = set_role(
        session, clock, actor, user, role_code, organization_id, facility_id, facility_ids
    )
    user.status = AccountStatus.ACTIVE
    revoke_user_sessions(session, user.id)
    audit_user_change(
        session,
        clock,
        actor,
        user.id,
        action="USER_ACTIVATED",
        before={**before, "role_code": before_role},
        after={"status": user.status, "role_code": assigned_role},
        reason=reason,
    )
    session.commit()
    return user


def reject_user(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    reason: str,
) -> User:
    user = ensure_manageable(session, actor, user_id)
    if user.status != AccountStatus.PENDING_APPROVAL:
        raise ConflictError("Only pending signup requests can be rejected.")
    before = {"status": user.status}
    user.status = AccountStatus.DEACTIVATED
    audit_user_change(
        session,
        clock,
        actor,
        user.id,
        action="USER_SIGNUP_REJECTED",
        before=before,
        after={"status": user.status},
        reason=reason,
    )
    session.commit()
    return user


def set_user_role(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    *,
    role_code: str,
    organization_id: uuid.UUID | None,
    facility_id: uuid.UUID | None,
    facility_ids: list[uuid.UUID],
    reason: str,
) -> User:
    user = ensure_manageable(session, actor, user_id)
    if user.status != AccountStatus.ACTIVE:
        raise ConflictError("Only active accounts can have their role changed.")
    if user.id == actor.user_id:
        raise ConflictError("Administrators cannot change their own role.")
    before_role, assigned_role = set_role(
        session, clock, actor, user, role_code, organization_id, facility_id, facility_ids
    )
    revoke_user_sessions(session, user.id)
    audit_user_change(
        session,
        clock,
        actor,
        user.id,
        action="USER_ROLE_CHANGED",
        before={"role_code": before_role},
        after={"role_code": assigned_role},
        reason=reason,
    )
    session.commit()
    return user


def revoke_user_role(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    reason: str,
) -> User:
    user = ensure_manageable(session, actor, user_id)
    if user.id == actor.user_id:
        raise ConflictError("Administrators cannot revoke their own role.")
    if user.status != AccountStatus.ACTIVE:
        raise ConflictError("Only active accounts can have their role revoked.")
    lock_system_admin_role(session)
    assignment = active_assignment(session, user.id, lock=True)
    if assignment is None:
        raise ConflictError("The account has no active role assignment.")
    role = session.get(Role, assignment.role_id)
    if role is None:
        raise ConflictError("The account's assigned role is unavailable.")
    if role.code == SYSTEM_ADMIN_ROLE:
        guard_last_system_admin(session, user)
    # Audit before revoking so the record keeps the scope the account had.
    audit_user_change(
        session,
        clock,
        actor,
        user.id,
        action="USER_ROLE_REVOKED",
        before={"role_code": role.code},
        after=None,
        reason=reason,
    )
    now = clock.now()
    assignment.revoked_at = now
    revoke_active_memberships(session, user.id, now)
    revoke_user_sessions(session, user.id)
    session.commit()
    return user


def set_user_status(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    *,
    status: str,
    reason: str,
) -> User:
    user = ensure_manageable(session, actor, user_id)
    if status not in _ADMIN_DISABLE_STATUSES:
        raise ValueError("Unsupported administrative status.")
    if user.status != AccountStatus.ACTIVE:
        raise ConflictError("Only active accounts can be suspended or deactivated.")
    if user.id == actor.user_id:
        raise ConflictError("Administrators cannot disable their own account.")
    guard_last_system_admin(session, user)
    before = {"status": user.status}
    user.status = status
    revoke_user_sessions(session, user.id)
    audit_user_change(
        session,
        clock,
        actor,
        user.id,
        action=f"USER_{status.upper()}",
        before=before,
        after={"status": status},
        reason=reason,
    )
    session.commit()
    return user


def add_membership(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    facility_id: uuid.UUID,
    reason: str,
) -> User:
    user = ensure_manageable(session, actor, user_id)
    organization_id = membership_organization(
        session, active_assignment(session, user.id, lock=True)
    )
    if not is_system_admin(actor) and organization_id not in actor.organization_ids:
        raise PermissionDeniedError("This administrator cannot manage that facility membership.")
    facility = session.get(Facility, facility_id)
    if facility is None or facility.organization_id != organization_id:
        raise PermissionDeniedError("The facility is outside the account's organization.")
    current = [
        row.facility_id
        for row in session.scalars(
            select(UserFacilityMembership).where(
                UserFacilityMembership.user_id == user.id,
                UserFacilityMembership.organization_id == organization_id,
                UserFacilityMembership.status == MembershipStatus.ACTIVE,
            )
        )
    ]
    replace_memberships(session, user.id, organization_id, [*current, facility_id], clock.now())
    revoke_user_sessions(session, user.id)
    audit_user_change(
        session,
        clock,
        actor,
        user.id,
        action="USER_FACILITY_MEMBERSHIP_ADDED",
        before=None,
        after={"facility_id": str(facility_id)},
        reason=reason,
    )
    session.commit()
    return user


def remove_membership(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    facility_id: uuid.UUID,
    reason: str,
) -> User:
    user = ensure_manageable(session, actor, user_id)
    assignment = active_assignment(session, user.id, lock=True)
    if assignment is not None and assignment.facility_id == facility_id:
        raise ConflictError("The facility used by the active role assignment cannot be removed.")
    membership = session.scalar(
        select(UserFacilityMembership)
        .where(
            UserFacilityMembership.user_id == user.id,
            UserFacilityMembership.facility_id == facility_id,
            UserFacilityMembership.status == MembershipStatus.ACTIVE,
        )
        .with_for_update()
    )
    if membership is None or (
        not is_system_admin(actor) and membership.organization_id not in actor.organization_ids
    ):
        raise NotFoundError("Facility membership not found.")
    membership.status = MembershipStatus.REVOKED
    membership.revoked_at = clock.now()
    revoke_user_sessions(session, user.id)
    audit_user_change(
        session,
        clock,
        actor,
        user.id,
        action="USER_FACILITY_MEMBERSHIP_REMOVED",
        before={"facility_id": str(facility_id)},
        after=None,
        reason=reason,
    )
    session.commit()
    return user


def reset_user_password(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    reason: str,
) -> str:
    """Set a one-time temporary password; the caller returns it once and never audits it."""
    user = ensure_manageable(session, actor, user_id)
    if user.id == actor.user_id:
        raise ConflictError("Use the account password-change flow to change your own password.")
    if user.status != AccountStatus.ACTIVE:
        raise ConflictError("Only active accounts can have their password reset.")
    before = {"must_change_password": user.must_change_password}
    temporary_password = secrets.token_urlsafe(_TEMPORARY_PASSWORD_BYTES)
    user.password_hash = hash_password(temporary_password)
    user.password_changed_at = clock.now()
    user.must_change_password = True
    revoke_user_sessions(session, user.id)
    audit_user_change(
        session,
        clock,
        actor,
        user.id,
        action="USER_PASSWORD_RESET",
        before=before,
        after={"must_change_password": True},
        reason=reason,
    )
    session.commit()
    return temporary_password
