"""Read-only views of accounts and the access an administrator may grant."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.actors import ActorContext
from app.core.errors import PermissionDeniedError
from app.core.permissions import OPERATIONAL_ROLES
from app.models.identity import (
    Organization,
    OrganizationStatus,
    Role,
    User,
    UserFacilityMembership,
    UserRoleAssignment,
)
from app.models.reference import Facility
from app.schemas.admin_users import (
    AdminAccessOptions,
    AdminFacilityOption,
    AdminOrganizationOption,
    AdminUserOut,
)
from app.services.admin_users.scope import (
    ORGANIZATION_ADMIN_REQUIRED,
    active_assignment,
    active_memberships_in_scope,
    ensure_manageable,
    is_system_admin,
    manageable_user_ids,
    scope_of,
)


def _user_out(
    user: User,
    assignment: UserRoleAssignment | None,
    role_code: str | None,
    memberships: Iterable[UserFacilityMembership],
) -> AdminUserOut:
    organization_ids, facility_ids = scope_of(assignment, memberships)
    return AdminUserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        status=user.status,
        must_change_password=user.must_change_password,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        role_code=role_code,
        role_organization_id=assignment.organization_id if assignment is not None else None,
        role_facility_id=assignment.facility_id if assignment is not None else None,
        organization_ids=sorted(organization_ids, key=str),
        facility_ids=sorted(facility_ids, key=str),
    )


def admin_user_out(session: Session, user: User) -> AdminUserOut:
    assignment = active_assignment(session, user.id)
    role = session.get(Role, assignment.role_id) if assignment is not None else None
    memberships = active_memberships_in_scope(session, [user.id])
    return _user_out(user, assignment, role.code if role is not None else None, memberships)


def _admin_users_out(session: Session, users: list[User]) -> list[AdminUserOut]:
    """`admin_user_out` for a page of accounts in two queries instead of three per account."""
    user_ids = [user.id for user in users]
    if not user_ids:
        return []
    # At most one active assignment per account (D-071).
    assignments = {
        assignment.user_id: (assignment, role_code)
        for assignment, role_code in session.execute(
            select(UserRoleAssignment, Role.code)
            .outerjoin(Role, Role.id == UserRoleAssignment.role_id)
            .where(
                UserRoleAssignment.user_id.in_(user_ids),
                UserRoleAssignment.revoked_at.is_(None),
            )
        ).tuples()
    }
    memberships: defaultdict[uuid.UUID, list[UserFacilityMembership]] = defaultdict(list)
    for membership in active_memberships_in_scope(session, user_ids):
        memberships[membership.user_id].append(membership)
    rows = []
    for user in users:
        assignment, role_code = assignments.get(user.id, (None, None))
        rows.append(_user_out(user, assignment, role_code, memberships[user.id]))
    return rows


def list_users(
    session: Session,
    actor: ActorContext,
    *,
    offset: int,
    page_size: int,
    status: str | None,
) -> tuple[list[AdminUserOut], int]:
    statement = select(User)
    if not is_system_admin(actor):
        statement = statement.where(User.id.in_(manageable_user_ids(actor)))
    if status is not None:
        statement = statement.where(User.status == status)
    total = (
        session.scalar(select(func.count()).select_from(statement.order_by(None).subquery())) or 0
    )
    users = list(
        session.scalars(
            statement.order_by(User.created_at.desc(), User.id).offset(offset).limit(page_size)
        )
    )
    return _admin_users_out(session, users), total


def access_options(session: Session, actor: ActorContext) -> AdminAccessOptions:
    system_admin = is_system_admin(actor)
    if not system_admin and not actor.organization_ids:
        raise PermissionDeniedError(ORGANIZATION_ADMIN_REQUIRED)
    roles = list(session.scalars(select(Role).order_by(Role.code)))
    if not system_admin:
        roles = [role for role in roles if role.code in OPERATIONAL_ROLES]
    org_stmt = select(Organization).where(Organization.status == OrganizationStatus.ACTIVE)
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
    return ensure_manageable(session, actor, user_id)
