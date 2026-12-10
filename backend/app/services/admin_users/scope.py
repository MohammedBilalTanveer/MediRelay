"""Who an administrator may manage, what an account reaches, and the shared audit record.

Scope rules (D-071, D-075):

* system administrators manage every account;
* organization administrators manage accounts in their organization scope that do **not** hold an
  administrative role, so they cannot suspend, re-scope or reset the password of a peer or
  superior administrator; such accounts are reported as not found, like out-of-scope accounts.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection, Iterable
from typing import Any

from sqlalchemy import Select, and_, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import NotFoundError, PermissionDeniedError
from app.core.permissions import ADMINISTRATIVE_ROLES, SYSTEM_ADMIN_ROLE
from app.models.identity import (
    MembershipStatus,
    Role,
    User,
    UserFacilityMembership,
    UserRoleAssignment,
)
from app.models.reference import Facility
from app.services.audit import write_audit

ORGANIZATION_ADMIN_REQUIRED = "An organization-scoped administrator role is required."


def is_system_admin(actor: ActorContext) -> bool:
    return actor.role_code == SYSTEM_ADMIN_ROLE


def _administrative_role_holders() -> Select[uuid.UUID]:
    return (
        select(UserRoleAssignment.user_id)
        .join(Role, Role.id == UserRoleAssignment.role_id)
        .where(
            UserRoleAssignment.revoked_at.is_(None),
            Role.code.in_(ADMINISTRATIVE_ROLES),
        )
    )


def manageable_user_ids(actor: ActorContext) -> Select[uuid.UUID]:
    """Accounts an organization administrator may see and manage (never called for sysadmins)."""
    if not actor.organization_ids:
        raise PermissionDeniedError(ORGANIZATION_ADMIN_REQUIRED)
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


def ensure_manageable(session: Session, actor: ActorContext, user_id: uuid.UUID) -> User:
    """Lock and return the target account, or 404 when it is outside the actor's scope."""
    user = session.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise NotFoundError("User not found.")
    if is_system_admin(actor):
        return user
    in_scope = session.scalar(
        select(User.id).where(User.id == user_id, User.id.in_(manageable_user_ids(actor)))
    )
    if in_scope is None:
        raise NotFoundError("User not found.")
    return user


def active_assignment(
    session: Session, user_id: uuid.UUID, *, lock: bool = False
) -> UserRoleAssignment | None:
    """The account's single active role assignment (D-071), optionally locked for update."""
    statement = select(UserRoleAssignment).where(
        UserRoleAssignment.user_id == user_id,
        UserRoleAssignment.revoked_at.is_(None),
    )
    return session.scalar(statement.with_for_update() if lock else statement)


def active_memberships_in_scope(
    session: Session, user_ids: Collection[uuid.UUID]
) -> list[UserFacilityMembership]:
    """Active memberships whose facility still belongs to the membership's organization."""
    return list(
        session.scalars(
            select(UserFacilityMembership)
            .join(Facility, Facility.id == UserFacilityMembership.facility_id)
            .where(
                UserFacilityMembership.user_id.in_(user_ids),
                UserFacilityMembership.status == MembershipStatus.ACTIVE,
                Facility.organization_id == UserFacilityMembership.organization_id,
            )
        )
    )


def scope_of(
    assignment: UserRoleAssignment | None, memberships: Iterable[UserFacilityMembership]
) -> tuple[set[uuid.UUID], set[uuid.UUID]]:
    """Organizations and facilities reached through a role assignment and memberships."""
    organizations: set[uuid.UUID] = set()
    facilities: set[uuid.UUID] = set()
    if assignment is not None:
        if assignment.organization_id is not None:
            organizations.add(assignment.organization_id)
        if assignment.facility_id is not None:
            facilities.add(assignment.facility_id)
    for membership in memberships:
        organizations.add(membership.organization_id)
        facilities.add(membership.facility_id)
    return organizations, facilities


def account_scope(
    session: Session, user_id: uuid.UUID, *, assignment: UserRoleAssignment | None
) -> tuple[set[uuid.UUID], set[uuid.UUID]]:
    """Organizations and facilities the account currently reaches through role and memberships."""
    return scope_of(assignment, active_memberships_in_scope(session, [user_id]))


def audit_user_change(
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
    """One audit row scoped to the account's current reach plus the acting administrator's."""
    assignment = active_assignment(session, user_id)
    organizations, facilities = account_scope(session, user_id, assignment=assignment)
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
