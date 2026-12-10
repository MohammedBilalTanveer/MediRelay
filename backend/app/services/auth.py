"""Password, account, role-scope and opaque-session application services."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import PermissionDeniedError
from app.core.passwords import (
    dummy_password_verify,
    hash_password,
    normalize_email,
    validate_password,
    verify_password,
)
from app.core.permissions import ROLE_PERMISSIONS, SYSTEM_ADMIN_ROLE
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
from app.models.identity import (
    Session as SessionModel,
)
from app.models.reference import Facility
from app.schemas.auth import AuthMeResponse, AuthSessionOut, AuthUser

logger = logging.getLogger("medirelay.auth")


def signup(
    session: Session,
    display_name: str,
    email: str,
    password: str,
    password_confirmation: str,
) -> User | None:
    policy_error = validate_password(password)
    if policy_error:
        raise ValueError(policy_error)
    if password != password_confirmation:
        raise ValueError("Password confirmation does not match.")
    normalized = normalize_email(email)
    password_hash = hash_password(password)
    existing = session.scalar(select(User).where(User.email == normalized))
    if existing is not None:
        logger.info("signup_request outcome=existing_or_duplicate")
        return None
    user = User(
        id=uuid.uuid4(),
        email=normalized,
        display_name=display_name.strip(),
        password_hash=password_hash,
        status=AccountStatus.PENDING_APPROVAL,
        password_changed_at=datetime.now(UTC),
        must_change_password=False,
    )
    session.add(user)
    session.flush()
    logger.info("signup_request outcome=created user_id=%s", user.id)
    return user


def authenticate(
    session: Session,
    email: str,
    password: str,
) -> User | None:
    normalized = normalize_email(email)
    user = session.scalar(select(User).where(User.email == normalized))
    if user is None:
        dummy_password_verify(password)
        logger.info("login_denied reason=unknown_account")
        return None
    if not verify_password(user.password_hash, password):
        logger.info("login_denied reason=invalid_password")
        return None
    if user.status != AccountStatus.ACTIVE:
        logger.info("login_denied reason=inactive_account user_id=%s", user.id)
        return None
    user.last_login_at = datetime.now(UTC)
    logger.info("login_succeeded user_id=%s", user.id)
    return user


def effective_access(
    session: Session,
    user: User,
) -> tuple[list[uuid.UUID], list[uuid.UUID], list[str], list[str]]:
    assignments = list(
        session.execute(
            select(UserRoleAssignment, Role)
            .join(Role, Role.id == UserRoleAssignment.role_id)
            .where(
                UserRoleAssignment.user_id == user.id,
                UserRoleAssignment.revoked_at.is_(None),
            )
        )
    )
    if len(assignments) > 1:
        logger.error("User has multiple active role assignments user_id=%s", user.id)
        raise PermissionDeniedError(
            "This account has conflicting active roles. Contact an administrator."
        )
    if not assignments:
        return [], [], [], []

    assignment, role = assignments[0]
    roles = [role.code]
    permissions = set(ROLE_PERMISSIONS.get(role.code, ()))
    organization_ids: set[uuid.UUID] = set()
    facility_ids: set[uuid.UUID] = set()
    if role.code == SYSTEM_ADMIN_ROLE:
        return (
            [],
            [],
            roles,
            sorted(permissions),
        )

    scope_organization_id = assignment.organization_id
    if assignment.facility_id is not None:
        facility = session.get(Facility, assignment.facility_id)
        if facility is None or (
            scope_organization_id is not None and facility.organization_id != scope_organization_id
        ):
            permissions.clear()
            return [], [], roles, []
        scope_organization_id = facility.organization_id
        facility_ids.add(facility.id)
    elif scope_organization_id is None:
        permissions.clear()
        return [], [], roles, []

    organization = session.get(Organization, scope_organization_id)
    if organization is None or organization.status != OrganizationStatus.ACTIVE:
        permissions.clear()
        return [], [], roles, []

    if assignment.facility_id is None:
        organization_ids.add(organization.id)
    memberships = session.scalars(
        select(UserFacilityMembership.facility_id)
        .join(Facility, Facility.id == UserFacilityMembership.facility_id)
        .where(
            UserFacilityMembership.user_id == user.id,
            UserFacilityMembership.organization_id == organization.id,
            UserFacilityMembership.status == MembershipStatus.ACTIVE,
            Facility.organization_id == organization.id,
        )
    )
    facility_ids.update(memberships)
    return (
        sorted(organization_ids, key=str),
        sorted(facility_ids, key=str),
        roles,
        sorted(permissions),
    )


def me(
    session: Session,
    user: User,
    csrf_token: str,
) -> AuthMeResponse:
    organization_ids, facility_ids, roles, permissions = effective_access(session, user)
    return AuthMeResponse(
        user=AuthUser(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            status=user.status,
            must_change_password=user.must_change_password,
            organization_ids=organization_ids,
            facility_ids=facility_ids,
            roles=roles,
            permissions=permissions,
        ),
        csrf_token=csrf_token,
    )


def session_items(
    session: Session,
    user: User,
    current_session_id: uuid.UUID,
) -> list[AuthSessionOut]:
    records = list(
        session.scalars(
            select(SessionModel).where(
                SessionModel.user_id == user.id,
                SessionModel.revoked_at.is_(None),
            )
        )
    )
    return [
        AuthSessionOut(
            id=record.id,
            is_current=record.id == current_session_id,
            created_at=record.created_at,
            last_seen_at=record.last_seen_at,
            idle_expires_at=record.idle_expires_at,
            absolute_expires_at=record.absolute_expires_at,
            user_agent_summary=record.user_agent_summary,
        )
        for record in records
    ]


def change_password(
    user: User,
    current_password: str,
    new_password: str,
) -> None:
    if not verify_password(user.password_hash, current_password):
        raise ValueError("Current password is incorrect.")
    policy_error = validate_password(new_password)
    if policy_error:
        raise ValueError(policy_error)
    user.password_hash = hash_password(new_password)
    user.password_changed_at = datetime.now(UTC)
    user.must_change_password = False
