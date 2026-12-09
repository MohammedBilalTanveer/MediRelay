"""Scoped user administration and auditable account lifecycle operations (API_CONTRACT §3.2a).

Scope rules (D-071, D-075):

* system administrators manage every account;
* organization administrators manage accounts in their organization scope that do **not** hold an
  administrative role, so they cannot suspend, re-scope or reset the password of a peer or
  superior administrator; such accounts are reported as not found, like out-of-scope accounts.

Every lifecycle command locks the target user row, validates the transition, ends the target's
sessions where access changes, writes one audit record and commits once.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.core.passwords import hash_password
from app.core.permissions import (
    ADMINISTRATIVE_ROLES,
    OPERATIONAL_ROLES,
    ORGANIZATION_ADMIN_ROLE,
    SYSTEM_ADMIN_ROLE,
)
from app.core.sessions import revoke_session
from app.models.identity import (
    AccountStatus,
    MembershipStatus,
    Organization,
    Role,
    User,
    UserFacilityMembership,
    UserRoleAssignment,
)
from app.models.identity import (
    Session as SessionModel,
)
from app.models.reference import Facility
from app.schemas.admin_users import (
    AdminAccessOptions,
    AdminFacilityOption,
    AdminOrganizationOption,
    AdminUserOut,
)
from app.services.audit import write_audit

__all__ = [
    "OPERATIONAL_ROLES",
    "access_options",
    "activate_user",
    "add_membership",
    "admin_user_out",
    "get_user",
    "list_users",
    "reject_user",
    "remove_membership",
    "reset_user_password",
    "revoke_user_role",
    "set_user_role",
    "set_user_status",
]

_ACTIVATABLE = frozenset({AccountStatus.PENDING_APPROVAL, AccountStatus.SUSPENDED})
_ADMIN_DISABLE_STATUSES = frozenset({AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED})


def _is_system_admin(actor: ActorContext) -> bool:
    return actor.role_code == SYSTEM_ADMIN_ROLE


# --- scope ---------------------------------------------------------------------------------


def _administrative_role_holders() -> Select[uuid.UUID]:
    return (
        select(UserRoleAssignment.user_id)
        .join(Role, Role.id == UserRoleAssignment.role_id)
        .where(
            UserRoleAssignment.revoked_at.is_(None),
            Role.code.in_(ADMINISTRATIVE_ROLES),
        )
    )


def _manageable_user_ids(actor: ActorContext) -> Select[uuid.UUID]:
    """Accounts an organization administrator may see and manage (never called for sysadmins)."""
    if not actor.organization_ids:
        raise PermissionDeniedError("An organization-scoped administrator role is required.")
    membership_facility = aliased(Facility)
    return (
        select(User.id)
        .outerjoin(
            UserRoleAssignment,
            and_(
                UserRoleAssignment.user_id == User.id,
                UserRoleAssignment.revoked_at.is_(None),
            ),
        )
        .outerjoin(Facility, Facility.id == UserRoleAssignment.facility_id)
        .outerjoin(
            UserFacilityMembership,
            and_(
                UserFacilityMembership.user_id == User.id,
                UserFacilityMembership.status == MembershipStatus.ACTIVE,
            ),
        )
        .outerjoin(
            membership_facility,
            membership_facility.id == UserFacilityMembership.facility_id,
        )
        .where(
            or_(
                UserRoleAssignment.organization_id.in_(actor.organization_ids),
                Facility.organization_id.in_(actor.organization_ids),
                and_(
                    UserFacilityMembership.organization_id.in_(actor.organization_ids),
                    membership_facility.organization_id == UserFacilityMembership.organization_id,
                ),
            ),
            User.id.not_in(_administrative_role_holders()),
        )
    )


def _ensure_manageable(session: Session, actor: ActorContext, user_id: uuid.UUID) -> User:
    """Lock and return the target account, or 404 when it is outside the actor's scope."""
    user = session.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise NotFoundError("User not found.")
    if _is_system_admin(actor):
        return user
    in_scope = session.scalar(
        select(User.id).where(User.id == user_id, User.id.in_(_manageable_user_ids(actor)))
    )
    if in_scope is None:
        raise NotFoundError("User not found.")
    return user


def _assignment(session: Session, user_id: uuid.UUID) -> UserRoleAssignment | None:
    return session.scalar(
        select(UserRoleAssignment)
        .where(
            UserRoleAssignment.user_id == user_id,
            UserRoleAssignment.revoked_at.is_(None),
        )
        .with_for_update()
    )


def _active_memberships_in_scope(
    session: Session, user_id: uuid.UUID
) -> list[UserFacilityMembership]:
    """Active memberships whose facility still belongs to the membership's organization."""
    return list(
        session.scalars(
            select(UserFacilityMembership)
            .join(Facility, Facility.id == UserFacilityMembership.facility_id)
            .where(
                UserFacilityMembership.user_id == user_id,
                UserFacilityMembership.status == MembershipStatus.ACTIVE,
                Facility.organization_id == UserFacilityMembership.organization_id,
            )
        )
    )


def _account_scope(
    session: Session, user_id: uuid.UUID, *, assignment: UserRoleAssignment | None
) -> tuple[set[uuid.UUID], set[uuid.UUID]]:
    """Organizations and facilities the account currently reaches through role and memberships."""
    organizations: set[uuid.UUID] = set()
    facilities: set[uuid.UUID] = set()
    if assignment is not None:
        if assignment.organization_id is not None:
            organizations.add(assignment.organization_id)
        if assignment.facility_id is not None:
            facilities.add(assignment.facility_id)
    for membership in _active_memberships_in_scope(session, user_id):
        organizations.add(membership.organization_id)
        facilities.add(membership.facility_id)
    return organizations, facilities


def _audit(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    *,
    action: str,
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
    reason: str,
) -> None:
    assignment = session.scalar(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user_id,
            UserRoleAssignment.revoked_at.is_(None),
        )
    )
    organizations, facilities = _account_scope(session, user_id, assignment=assignment)
    if assignment is not None and assignment.facility_id is not None:
        facility = session.get(Facility, assignment.facility_id)
        if facility is not None:
            organizations.add(facility.organization_id)
    organizations.update(actor.organization_ids)
    facilities.update(actor.facility_ids)
    write_audit(
        session,
        clock,
        action=action,
        entity_type="user",
        entity_id=user_id,
        before=before,
        after=after,
        reason=reason,
        actor=actor,
        scope_organization_ids=organizations,
        scope_facility_ids=facilities,
    )


# --- reads ---------------------------------------------------------------------------------


def admin_user_out(session: Session, user: User) -> AdminUserOut:
    assignment = session.scalar(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.revoked_at.is_(None),
        )
    )
    role = session.get(Role, assignment.role_id) if assignment is not None else None
    organization_ids, facility_ids = _account_scope(session, user.id, assignment=assignment)
    return AdminUserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        status=user.status,
        must_change_password=user.must_change_password,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        role_code=role.code if role is not None else None,
        role_organization_id=assignment.organization_id if assignment is not None else None,
        role_facility_id=assignment.facility_id if assignment is not None else None,
        organization_ids=sorted(organization_ids, key=str),
        facility_ids=sorted(facility_ids, key=str),
    )


def list_users(
    session: Session,
    actor: ActorContext,
    *,
    offset: int,
    page_size: int,
    status: str | None,
) -> tuple[list[AdminUserOut], int]:
    statement = select(User)
    if not _is_system_admin(actor):
        statement = statement.where(User.id.in_(_manageable_user_ids(actor)))
    if status is not None:
        statement = statement.where(User.status == status)
    total = (
        session.scalar(select(func.count()).select_from(statement.order_by(None).subquery())) or 0
    )
    users = session.scalars(
        statement.order_by(User.created_at.desc(), User.id).offset(offset).limit(page_size)
    )
    return [admin_user_out(session, user) for user in users], total


def access_options(session: Session, actor: ActorContext) -> AdminAccessOptions:
    system_admin = _is_system_admin(actor)
    if not system_admin and not actor.organization_ids:
        raise PermissionDeniedError("An organization-scoped administrator role is required.")
    roles = list(session.scalars(select(Role).order_by(Role.code)))
    if not system_admin:
        roles = [role for role in roles if role.code in OPERATIONAL_ROLES]
    org_stmt = select(Organization).where(Organization.status == "active")
    facility_stmt = select(Facility)
    if not system_admin:
        org_stmt = org_stmt.where(Organization.id.in_(actor.organization_ids))
        facility_stmt = facility_stmt.where(Facility.organization_id.in_(actor.organization_ids))
    organizations = list(session.scalars(org_stmt.order_by(Organization.name)))
    facilities = list(session.scalars(facility_stmt.order_by(Facility.name)))
    return AdminAccessOptions(
        role_codes=[role.code for role in roles],
        organizations=[
            AdminOrganizationOption(id=org.id, code=org.code, name=org.name)
            for org in organizations
        ],
        facilities=[
            AdminFacilityOption(
                id=facility.id,
                organization_id=facility.organization_id,
                code=facility.code,
                name=facility.name,
            )
            for facility in facilities
        ],
    )


def get_user(session: Session, actor: ActorContext, user_id: uuid.UUID) -> User:
    return _ensure_manageable(session, actor, user_id)


# --- role assignment -----------------------------------------------------------------------


def _lock_system_admin_role(session: Session) -> Role:
    role = session.scalar(select(Role).where(Role.code == SYSTEM_ADMIN_ROLE).with_for_update())
    if role is None:
        raise ConflictError("The system administrator role is unavailable.")
    return role


def _guard_last_system_admin(session: Session, user: User) -> None:
    system_admin = _lock_system_admin_role(session)
    assignment = _assignment(session, user.id)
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
    if organization is None or organization.status != "active":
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
    if not _is_system_admin(actor) and role_code not in OPERATIONAL_ROLES:
        raise PermissionDeniedError("This administrator cannot assign that role.")
    _check_scope_shape(role_code, organization_id, facility_id, facility_ids)
    if role_code == SYSTEM_ADMIN_ROLE:
        return role, None, []
    scope_organization_id = _scope_organization(session, organization_id, facility_id)
    if not _is_system_admin(actor) and scope_organization_id not in actor.organization_ids:
        raise PermissionDeniedError("This administrator cannot assign access outside its scope.")
    selected = _selected_facilities(session, scope_organization_id, facility_id, facility_ids)
    return role, scope_organization_id, selected


def _revoke_active_memberships(session: Session, user_id: uuid.UUID, now: datetime) -> None:
    for membership in session.scalars(
        select(UserFacilityMembership).where(
            UserFacilityMembership.user_id == user_id,
            UserFacilityMembership.status == MembershipStatus.ACTIVE,
        )
    ):
        membership.status = MembershipStatus.REVOKED
        membership.revoked_at = now


def _replace_memberships(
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


def _set_role(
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
    _lock_system_admin_role(session)
    role, scope_organization_id, selected_facilities = _validate_assignment(
        session, actor, role_code, organization_id, facility_id, facility_ids
    )
    current = _assignment(session, user.id)
    current_role = session.get(Role, current.role_id) if current is not None else None
    before_role = current_role.code if current_role is not None else None
    if before_role == SYSTEM_ADMIN_ROLE and role_code != SYSTEM_ADMIN_ROLE:
        _guard_last_system_admin(session, user)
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
            _revoke_active_memberships(session, user.id, now)
        _assign_role(session, actor, user.id, role, scope_organization_id, facility_id, now)
    if scope_organization_id is not None:
        _replace_memberships(session, user.id, scope_organization_id, selected_facilities, now)
    return before_role, role.code


def _revoke_user_sessions(session: Session, user_id: uuid.UUID) -> None:
    for record in session.scalars(
        select(SessionModel).where(
            SessionModel.user_id == user_id,
            SessionModel.revoked_at.is_(None),
        )
    ):
        revoke_session(session, record)


# --- lifecycle commands --------------------------------------------------------------------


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
    user = _ensure_manageable(session, actor, user_id)
    if user.status not in _ACTIVATABLE:
        raise ConflictError("Only pending or suspended accounts can be activated.")
    before = {"status": user.status}
    before_role, assigned_role = _set_role(
        session, clock, actor, user, role_code, organization_id, facility_id, facility_ids
    )
    user.status = AccountStatus.ACTIVE
    _revoke_user_sessions(session, user.id)
    _audit(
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
    user = _ensure_manageable(session, actor, user_id)
    if user.status != AccountStatus.PENDING_APPROVAL:
        raise ConflictError("Only pending signup requests can be rejected.")
    before = {"status": user.status}
    user.status = AccountStatus.DEACTIVATED
    _audit(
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
    user = _ensure_manageable(session, actor, user_id)
    if user.status != AccountStatus.ACTIVE:
        raise ConflictError("Only active accounts can have their role changed.")
    if user.id == actor.user_id:
        raise ConflictError("Administrators cannot change their own role.")
    before_role, assigned_role = _set_role(
        session, clock, actor, user, role_code, organization_id, facility_id, facility_ids
    )
    _revoke_user_sessions(session, user.id)
    _audit(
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
    user = _ensure_manageable(session, actor, user_id)
    if user.id == actor.user_id:
        raise ConflictError("Administrators cannot revoke their own role.")
    if user.status != AccountStatus.ACTIVE:
        raise ConflictError("Only active accounts can have their role revoked.")
    _lock_system_admin_role(session)
    assignment = _assignment(session, user.id)
    if assignment is None:
        raise ConflictError("The account has no active role assignment.")
    role = session.get(Role, assignment.role_id)
    if role is None:
        raise ConflictError("The account's assigned role is unavailable.")
    if role.code == SYSTEM_ADMIN_ROLE:
        _guard_last_system_admin(session, user)
    # Audit before revoking so the record keeps the scope the account had.
    _audit(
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
    _revoke_active_memberships(session, user.id, now)
    _revoke_user_sessions(session, user.id)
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
    user = _ensure_manageable(session, actor, user_id)
    if status not in _ADMIN_DISABLE_STATUSES:
        raise ValueError("Unsupported administrative status.")
    if user.status != AccountStatus.ACTIVE:
        raise ConflictError("Only active accounts can be suspended or deactivated.")
    if user.id == actor.user_id:
        raise ConflictError("Administrators cannot disable their own account.")
    _guard_last_system_admin(session, user)
    before = {"status": user.status}
    user.status = status
    _revoke_user_sessions(session, user.id)
    _audit(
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


def _membership_organization(session: Session, assignment: UserRoleAssignment | None) -> uuid.UUID:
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


def add_membership(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    facility_id: uuid.UUID,
    reason: str,
) -> User:
    user = _ensure_manageable(session, actor, user_id)
    organization_id = _membership_organization(session, _assignment(session, user.id))
    if not _is_system_admin(actor) and organization_id not in actor.organization_ids:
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
    _replace_memberships(session, user.id, organization_id, [*current, facility_id], clock.now())
    _revoke_user_sessions(session, user.id)
    _audit(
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
    user = _ensure_manageable(session, actor, user_id)
    assignment = _assignment(session, user.id)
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
        not _is_system_admin(actor) and membership.organization_id not in actor.organization_ids
    ):
        raise NotFoundError("Facility membership not found.")
    membership.status = MembershipStatus.REVOKED
    membership.revoked_at = clock.now()
    _revoke_user_sessions(session, user.id)
    _audit(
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
    user = _ensure_manageable(session, actor, user_id)
    if user.id == actor.user_id:
        raise ConflictError("Use the account password-change flow to change your own password.")
    if user.status != AccountStatus.ACTIVE:
        raise ConflictError("Only active accounts can have their password reset.")
    before = {"must_change_password": user.must_change_password}
    temporary_password = secrets.token_urlsafe(24)
    user.password_hash = hash_password(temporary_password)
    user.password_changed_at = clock.now()
    user.must_change_password = True
    _revoke_user_sessions(session, user.id)
    _audit(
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
