"""Scoped user administration and auditable account lifecycle operations."""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.core.passwords import hash_password
from app.core.sessions import revoke_session
from app.models.identity import (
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

OPERATIONAL_ROLES = frozenset(
    {
        "approver",
        "facility_manager",
        "inventory_officer",
        "logistics_officer",
        "procurement_officer",
        "viewer",
    }
)


def _manageable_user_ids(session: Session, actor: ActorContext) -> Select[uuid.UUID]:
    if actor.role_code == "system_admin":
        return select(User.id)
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
                UserFacilityMembership.status == "active",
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
            )
        )
    )


def _ensure_manageable(session: Session, actor: ActorContext, user_id: uuid.UUID) -> User:
    user = session.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise NotFoundError("User not found.")
    if actor.role_code == "system_admin":
        return user
    if (
        session.scalar(
            select(User.id).where(
                User.id == user_id,
                User.id.in_(_manageable_user_ids(session, actor)),
            )
        )
        is None
    ):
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


def _scope_for_audit(session: Session, user_id: uuid.UUID) -> tuple[set[uuid.UUID], set[uuid.UUID]]:
    organizations: set[uuid.UUID] = set()
    facilities: set[uuid.UUID] = set()
    assignment = session.scalar(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user_id,
            UserRoleAssignment.revoked_at.is_(None),
        )
    )
    if assignment is not None:
        if assignment.organization_id is not None:
            organizations.add(assignment.organization_id)
        if assignment.facility_id is not None:
            facilities.add(assignment.facility_id)
            facility = session.get(Facility, assignment.facility_id)
            if facility is not None:
                organizations.add(facility.organization_id)
    memberships = session.scalars(
        select(UserFacilityMembership)
        .join(Facility, Facility.id == UserFacilityMembership.facility_id)
        .where(
            UserFacilityMembership.user_id == user_id,
            UserFacilityMembership.status == "active",
            Facility.organization_id == UserFacilityMembership.organization_id,
        )
    )
    for membership in memberships:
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
    organizations, facilities = _scope_for_audit(session, user_id)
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


def admin_user_out(session: Session, user: User) -> AdminUserOut:
    assignment = session.scalar(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.revoked_at.is_(None),
        )
    )
    role = session.get(Role, assignment.role_id) if assignment is not None else None
    organization_ids: set[uuid.UUID] = set()
    facility_ids: set[uuid.UUID] = set()
    if assignment is not None:
        if assignment.organization_id is not None:
            organization_ids.add(assignment.organization_id)
        if assignment.facility_id is not None:
            facility_ids.add(assignment.facility_id)
    memberships = session.scalars(
        select(UserFacilityMembership)
        .join(Facility, Facility.id == UserFacilityMembership.facility_id)
        .where(
            UserFacilityMembership.user_id == user.id,
            UserFacilityMembership.status == "active",
            Facility.organization_id == UserFacilityMembership.organization_id,
        )
    )
    for membership in memberships:
        organization_ids.add(membership.organization_id)
        facility_ids.add(membership.facility_id)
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
    if actor.role_code != "system_admin":
        statement = statement.where(User.id.in_(_manageable_user_ids(session, actor)))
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
    roles = list(session.scalars(select(Role).order_by(Role.code)))
    if actor.role_code != "system_admin":
        if not actor.organization_ids:
            raise PermissionDeniedError("An organization-scoped administrator role is required.")
        roles = [role for role in roles if role.code in OPERATIONAL_ROLES]
    org_stmt = select(Organization).where(Organization.status == "active")
    if actor.role_code != "system_admin":
        org_stmt = org_stmt.where(Organization.id.in_(actor.organization_ids))
    organizations = list(session.scalars(org_stmt.order_by(Organization.name)))
    facility_stmt = select(Facility)
    if actor.role_code != "system_admin":
        facility_stmt = facility_stmt.where(Facility.organization_id.in_(actor.organization_ids))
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


def _lock_system_admin_role(session: Session) -> Role:
    role = session.scalar(select(Role).where(Role.code == "system_admin").with_for_update())
    if role is None:
        raise ConflictError("The system administrator role is unavailable.")
    return role


def _guard_last_system_admin(session: Session, user: User) -> None:
    system_admin = _lock_system_admin_role(session)
    assignment = _assignment(session, user.id)
    if assignment is None or assignment.role_id != system_admin.id or user.status != "active":
        return
    count = session.scalar(
        select(func.count(User.id))
        .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
        .where(
            User.status == "active",
            UserRoleAssignment.role_id == system_admin.id,
            UserRoleAssignment.revoked_at.is_(None),
        )
    )
    if count is None or count <= 1:
        raise ConflictError("The last active system administrator cannot be disabled.")


def _validate_assignment(
    session: Session,
    actor: ActorContext,
    role_code: str,
    organization_id: uuid.UUID | None,
    facility_id: uuid.UUID | None,
    facility_ids: list[uuid.UUID],
) -> tuple[Role, uuid.UUID | None, list[uuid.UUID]]:
    role = session.scalar(select(Role).where(Role.code == role_code))
    if role is None:
        raise ConflictError("The requested role is unavailable.")
    is_system_admin = actor.role_code == "system_admin"
    if not is_system_admin and role_code not in OPERATIONAL_ROLES:
        raise PermissionDeniedError("This administrator cannot assign that role.")
    if role_code == "system_admin":
        if organization_id is not None or facility_id is not None or facility_ids:
            raise ConflictError("System administrator assignments must be global.")
        return role, None, []
    if role_code == "organization_admin":
        if organization_id is None or facility_id is not None:
            raise ConflictError("Organization administrators require an organization scope.")
    elif (organization_id is None) == (facility_id is None):
        raise ConflictError("Choose exactly one organization or facility scope.")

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
    if not is_system_admin and scope_organization_id not in actor.organization_ids:
        raise PermissionDeniedError("This administrator cannot assign access outside its scope.")

    selected_facilities = set(facility_ids)
    if facility_id is not None:
        selected_facilities.add(facility_id)
    if selected_facilities:
        facilities = list(
            session.scalars(select(Facility).where(Facility.id.in_(selected_facilities)))
        )
        if len(facilities) != len(selected_facilities) or any(
            facility.organization_id != scope_organization_id for facility in facilities
        ):
            raise PermissionDeniedError(
                "Every assigned facility must belong to the selected organization."
            )
    return role, scope_organization_id, sorted(selected_facilities, key=str)


def _replace_memberships(
    session: Session,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
    facility_ids: list[uuid.UUID],
) -> None:
    now = datetime.now(UTC)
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
        if row.facility_id in requested and row.status != "active":
            row.status = "active"
            row.revoked_at = None
        elif row.facility_id not in requested and row.status == "active":
            row.status = "revoked"
            row.revoked_at = now
    for facility_id in requested - existing_by_facility.keys():
        session.add(
            UserFacilityMembership(
                id=uuid.uuid4(),
                user_id=user_id,
                organization_id=organization_id,
                facility_id=facility_id,
                status="active",
            )
        )


def _set_role(
    session: Session,
    actor: ActorContext,
    user: User,
    role_code: str,
    organization_id: uuid.UUID | None,
    facility_id: uuid.UUID | None,
    facility_ids: list[uuid.UUID],
) -> tuple[str | None, str]:
    _lock_system_admin_role(session)
    role, scope_organization_id, selected_facilities = _validate_assignment(
        session, actor, role_code, organization_id, facility_id, facility_ids
    )
    current = _assignment(session, user.id)
    current_role = session.get(Role, current.role_id) if current is not None else None
    before_role = current_role.code if current_role is not None else None
    if (
        current_role is not None
        and current_role.code == "system_admin"
        and role_code != "system_admin"
    ):
        _guard_last_system_admin(session, user)
    if (
        current is None
        or current.role_id != role.id
        or current.organization_id != scope_organization_id
        or current.facility_id != facility_id
    ):
        now = datetime.now(UTC)
        if current is not None:
            current.revoked_at = now
            for membership in session.scalars(
                select(UserFacilityMembership).where(
                    UserFacilityMembership.user_id == user.id,
                    UserFacilityMembership.status == "active",
                )
            ):
                membership.status = "revoked"
                membership.revoked_at = now
        previous = session.scalar(
            select(UserRoleAssignment).where(
                UserRoleAssignment.user_id == user.id,
                UserRoleAssignment.role_id == role.id,
                UserRoleAssignment.organization_id == scope_organization_id,
                UserRoleAssignment.facility_id == facility_id,
            )
        )
        if previous is not None:
            previous.revoked_at = None
            previous.assigned_by = actor.user_id
            previous.assigned_at = now
        else:
            session.add(
                UserRoleAssignment(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    role_id=role.id,
                    organization_id=scope_organization_id,
                    facility_id=facility_id,
                    assigned_by=actor.user_id,
                    assigned_at=now,
                )
            )
    if scope_organization_id is not None:
        _replace_memberships(session, user.id, scope_organization_id, selected_facilities)
    return before_role, role.code


def _revoke_user_sessions(session: Session, user_id: uuid.UUID) -> None:
    for record in session.scalars(
        select(SessionModel).where(
            SessionModel.user_id == user_id,
            SessionModel.revoked_at.is_(None),
        )
    ):
        revoke_session(session, record)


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
    if user.status not in {"pending_approval", "suspended"}:
        raise ConflictError("Only pending or suspended accounts can be activated.")
    before = {"status": user.status}
    before_role, assigned_role = _set_role(
        session, actor, user, role_code, organization_id, facility_id, facility_ids
    )
    user.status = "active"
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
    if user.status != "pending_approval":
        raise ConflictError("Only pending signup requests can be rejected.")
    before = {"status": user.status}
    user.status = "deactivated"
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
    if user.status != "active":
        raise ConflictError("Only active accounts can have their role changed.")
    if user.id == actor.user_id:
        raise ConflictError("Administrators cannot change their own role.")
    before_role, assigned_role = _set_role(
        session, actor, user, role_code, organization_id, facility_id, facility_ids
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
    if user.status != "active":
        raise ConflictError("Only active accounts can have their role revoked.")
    _lock_system_admin_role(session)
    assignment = _assignment(session, user.id)
    if assignment is None:
        raise ConflictError("The account has no active role assignment.")
    role = session.get(Role, assignment.role_id)
    if role is None:
        raise ConflictError("The account's assigned role is unavailable.")
    if role.code == "system_admin":
        _guard_last_system_admin(session, user)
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
    now = datetime.now(UTC)
    assignment.revoked_at = now
    for membership in session.scalars(
        select(UserFacilityMembership).where(
            UserFacilityMembership.user_id == user.id,
            UserFacilityMembership.status == "active",
        )
    ):
        membership.status = "revoked"
        membership.revoked_at = now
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
    if status not in {"suspended", "deactivated"}:
        raise ValueError("Unsupported administrative status.")
    if user.status != "active":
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


def add_membership(
    session: Session,
    clock: Clock,
    actor: ActorContext,
    user_id: uuid.UUID,
    facility_id: uuid.UUID,
    reason: str,
) -> User:
    user = _ensure_manageable(session, actor, user_id)
    assignment = _assignment(session, user.id)
    if assignment is None:
        raise ConflictError("Assign a role and organization scope before adding memberships.")
    if assignment.organization_id is not None:
        organization_id = assignment.organization_id
    else:
        primary_facility = session.get(Facility, assignment.facility_id)
        if primary_facility is None:
            raise ConflictError("The user's active facility scope is unavailable.")
        organization_id = primary_facility.organization_id
    if actor.role_code != "system_admin" and organization_id not in actor.organization_ids:
        raise PermissionDeniedError("This administrator cannot manage that facility membership.")
    facility = session.get(Facility, facility_id)
    if facility is None or facility.organization_id != organization_id:
        raise PermissionDeniedError("The facility is outside the account's organization.")
    _replace_memberships(
        session,
        user.id,
        organization_id,
        [
            row.facility_id
            for row in session.scalars(
                select(UserFacilityMembership).where(
                    UserFacilityMembership.user_id == user.id,
                    UserFacilityMembership.organization_id == organization_id,
                    UserFacilityMembership.status == "active",
                )
            )
        ]
        + [facility_id],
    )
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
            UserFacilityMembership.status == "active",
        )
        .with_for_update()
    )
    if membership is None:
        raise NotFoundError("Facility membership not found.")
    if (
        actor.role_code != "system_admin"
        and membership.organization_id not in actor.organization_ids
    ):
        raise NotFoundError("Facility membership not found.")
    membership.status = "revoked"
    membership.revoked_at = datetime.now(UTC)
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
    user = _ensure_manageable(session, actor, user_id)
    if user.id == actor.user_id:
        raise ConflictError("Use the account password-change flow to change your own password.")
    if user.status != "active":
        raise ConflictError("Only active accounts can have their password reset.")
    before = {"must_change_password": user.must_change_password}
    temporary_password = secrets.token_urlsafe(24)
    user.password_hash = hash_password(temporary_password)
    user.password_changed_at = datetime.now(UTC)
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


def get_user(session: Session, actor: ActorContext, user_id: uuid.UUID) -> User:
    return _ensure_manageable(session, actor, user_id)
