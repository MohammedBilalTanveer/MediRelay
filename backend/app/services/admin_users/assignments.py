"""Role assignment, facility memberships and session revocation for account changes (D-071)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.core.permissions import OPERATIONAL_ROLES, ORGANIZATION_ADMIN_ROLE, SYSTEM_ADMIN_ROLE
from app.core.sessions import revoke_session
from app.models.identity import (
    AccountStatus,
    MembershipStatus,
    Organization,
    OrganizationStatus,
    Role,
    User,
    UserFacilityMembership,
    UserRoleAssignment,
)
from app.models.identity import Session as SessionModel
from app.models.reference import Facility
from app.services.admin_users.scope import active_assignment, is_system_admin

# --- system administrator protection -------------------------------------------------------


def lock_system_admin_role(session: Session) -> Role:
    """Serialize role changes that could remove the last active system administrator."""
    role = session.scalar(select(Role).where(Role.code == SYSTEM_ADMIN_ROLE).with_for_update())
    if role is None:
        raise ConflictError("The system administrator role is unavailable.")
    return role


def guard_last_system_admin(session: Session, user: User) -> None:
    system_admin = lock_system_admin_role(session)
    assignment = active_assignment(session, user.id, lock=True)
    if (
        assignment is None
        or assignment.role_id != system_admin.id
        or user.status != AccountStatus.ACTIVE
    ):
        return
    count = session.scalar(
        select(func.count(User.id))
        .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
        .where(
            User.status == AccountStatus.ACTIVE,
            UserRoleAssignment.role_id == system_admin.id,
            UserRoleAssignment.revoked_at.is_(None),
        )
    )
    if count is None or count <= 1:
        raise ConflictError("The last active system administrator cannot be disabled.")


# --- assignment validation -----------------------------------------------------------------


def _check_scope_shape(
    role_code: str,
    organization_id: uuid.UUID | None,
    facility_id: uuid.UUID | None,
    facility_ids: list[uuid.UUID],
) -> None:
    """System admins are global; org admins need an organization; others need exactly one scope."""
    if role_code == SYSTEM_ADMIN_ROLE:
        if organization_id is not None or facility_id is not None or facility_ids:
            raise ConflictError("System administrator assignments must be global.")
    elif role_code == ORGANIZATION_ADMIN_ROLE:
        if organization_id is None or facility_id is not None:
            raise ConflictError("Organization administrators require an organization scope.")
    elif (organization_id is None) == (facility_id is None):
        raise ConflictError("Choose exactly one organization or facility scope.")


def _scope_organization(
    session: Session, organization_id: uuid.UUID | None, facility_id: uuid.UUID | None
) -> uuid.UUID:
    """The active organization a non-global assignment belongs to."""
    scope_organization_id = organization_id
    if facility_id is not None:
        facility = session.get(Facility, facility_id)
        if facility is None:
            raise NotFoundError("Facility not found.")
        scope_organization_id = facility.organization_id
    if scope_organization_id is None:
        raise ConflictError("An organization scope is required.")
    organization = session.get(Organization, scope_organization_id)
    if organization is None or organization.status != OrganizationStatus.ACTIVE:
        raise ConflictError("The requested organization is not active.")
    return scope_organization_id


def _selected_facilities(
    session: Session,
    organization_id: uuid.UUID,
    facility_id: uuid.UUID | None,
    facility_ids: list[uuid.UUID],
) -> list[uuid.UUID]:
    """Primary facility plus memberships; every one must belong to the scope organization."""
    selected = set(facility_ids)
    if facility_id is not None:
        selected.add(facility_id)
    if selected:
        facilities = list(session.scalars(select(Facility).where(Facility.id.in_(selected))))
        if len(facilities) != len(selected) or any(
            facility.organization_id != organization_id for facility in facilities
        ):
            raise PermissionDeniedError(
                "Every assigned facility must belong to the selected organization."
            )
    return sorted(selected, key=str)


def _validate_assignment(
    session: Session,
    actor: ActorContext,
    role_code: str,
    organization_id: uuid.UUID | None,
    facility_id: uuid.UUID | None,
    facility_ids: list[uuid.UUID],
) -> tuple[Role, uuid.UUID | None, list[uuid.UUID]]:
    """Return the role, its organization scope (None when global) and the facility memberships."""
    role = session.scalar(select(Role).where(Role.code == role_code))
    if role is None:
        raise ConflictError("The requested role is unavailable.")
    if not is_system_admin(actor) and role_code not in OPERATIONAL_ROLES:
        raise PermissionDeniedError("This administrator cannot assign that role.")
    _check_scope_shape(role_code, organization_id, facility_id, facility_ids)
    if role_code == SYSTEM_ADMIN_ROLE:
        return role, None, []
    scope_organization_id = _scope_organization(session, organization_id, facility_id)
    if not is_system_admin(actor) and scope_organization_id not in actor.organization_ids:
        raise PermissionDeniedError("This administrator cannot assign access outside its scope.")
    selected = _selected_facilities(session, scope_organization_id, facility_id, facility_ids)
    return role, scope_organization_id, selected


# --- memberships ---------------------------------------------------------------------------


def revoke_active_memberships(session: Session, user_id: uuid.UUID, now: datetime) -> None:
    for membership in session.scalars(
        select(UserFacilityMembership).where(
            UserFacilityMembership.user_id == user_id,
            UserFacilityMembership.status == MembershipStatus.ACTIVE,
        )
    ):
        membership.status = MembershipStatus.REVOKED
        membership.revoked_at = now


def replace_memberships(
    session: Session,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
    facility_ids: list[uuid.UUID],
    now: datetime,
) -> None:
    """Make exactly `facility_ids` the active memberships within one organization."""
    existing = list(
        session.scalars(
            select(UserFacilityMembership)
            .where(
                UserFacilityMembership.user_id == user_id,
                UserFacilityMembership.organization_id == organization_id,
            )
            .with_for_update()
        )
    )
    requested = set(facility_ids)
    existing_by_facility = {row.facility_id: row for row in existing}
    for row in existing:
        if row.facility_id in requested and row.status != MembershipStatus.ACTIVE:
            row.status = MembershipStatus.ACTIVE
            row.revoked_at = None
        elif row.facility_id not in requested and row.status == MembershipStatus.ACTIVE:
            row.status = MembershipStatus.REVOKED
            row.revoked_at = now
    for facility_id in requested - existing_by_facility.keys():
        session.add(
            UserFacilityMembership(
                id=uuid.uuid4(),
                user_id=user_id,
                organization_id=organization_id,
                facility_id=facility_id,
                status=MembershipStatus.ACTIVE,
            )
        )


def membership_organization(session: Session, assignment: UserRoleAssignment | None) -> uuid.UUID:
    """Organization that new memberships must belong to: the role's organization scope."""
    if assignment is None:
        raise ConflictError("Assign a role and organization scope before adding memberships.")
    if assignment.organization_id is not None:
        return assignment.organization_id
    primary_facility = (
        session.get(Facility, assignment.facility_id)
        if assignment.facility_id is not None
        else None
    )
    if primary_facility is None:
        raise ConflictError("The user's active facility scope is unavailable.")
    return primary_facility.organization_id


# --- role replacement ----------------------------------------------------------------------


def _assign_role(
    session: Session,
    actor: ActorContext,
    user_id: uuid.UUID,
    role: Role,
    organization_id: uuid.UUID | None,
    facility_id: uuid.UUID | None,
    now: datetime,
) -> None:
    """Reactivate a matching historical assignment or create a new one (one active role, D-071)."""
    previous = session.scalar(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user_id,
            UserRoleAssignment.role_id == role.id,
            UserRoleAssignment.organization_id == organization_id,
            UserRoleAssignment.facility_id == facility_id,
        )
    )
    if previous is not None:
        previous.revoked_at = None
        previous.assigned_by = actor.user_id
        previous.assigned_at = now
        return
    session.add(
        UserRoleAssignment(
            id=uuid.uuid4(),
            user_id=user_id,
            role_id=role.id,
            organization_id=organization_id,
            facility_id=facility_id,
            assigned_by=actor.user_id,
            assigned_at=now,
        )
    )


def set_role(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user: User,
    role_code: str,
    organization_id: uuid.UUID | None,
    facility_id: uuid.UUID | None,
    facility_ids: list[uuid.UUID],
) -> tuple[str | None, str]:
    """Replace the account's role and memberships; returns (previous role code, new role code)."""
    lock_system_admin_role(session)
    role, scope_organization_id, selected_facilities = _validate_assignment(
        session, actor, role_code, organization_id, facility_id, facility_ids
    )
    current = active_assignment(session, user.id, lock=True)
    current_role = session.get(Role, current.role_id) if current is not None else None
    before_role = current_role.code if current_role is not None else None
    if before_role == SYSTEM_ADMIN_ROLE and role_code != SYSTEM_ADMIN_ROLE:
        guard_last_system_admin(session, user)
    now = clock.now()
    unchanged = (
        current is not None
        and current.role_id == role.id
        and current.organization_id == scope_organization_id
        and current.facility_id == facility_id
    )
    if not unchanged:
        if current is not None:
            current.revoked_at = now
            revoke_active_memberships(session, user.id, now)
        _assign_role(session, actor, user.id, role, scope_organization_id, facility_id, now)
    if scope_organization_id is not None:
        replace_memberships(session, user.id, scope_organization_id, selected_facilities, now)
    return before_role, role.code


# --- sessions ------------------------------------------------------------------------------


def revoke_user_sessions(session: Session, user_id: uuid.UUID) -> None:
    """End every live session of the account so changed access applies immediately."""
    for record in session.scalars(
        select(SessionModel).where(
            SessionModel.user_id == user_id,
            SessionModel.revoked_at.is_(None),
        )
    ):
        revoke_session(record)
