"""Password, account, role-scope and opaque-session application services."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.passwords import (
    dummy_password_verify,
    hash_password,
    normalize_email,
    validate_password,
    verify_password,
)
from app.core.permissions import ROLE_PERMISSIONS
from app.models.identity import (
    Role,
    User,
    UserFacilityMembership,
    UserRoleAssignment,
)
from app.models.identity import (
    Session as SessionModel,
)
from app.schemas.auth import AuthMeResponse, AuthSessionOut, AuthUser


def signup(
    session: Session,
    display_name: str,
    email: str,
    password: str,
    password_confirmation: str,
) -> User:
    policy_error = validate_password(password)
    if policy_error:
        raise ValueError(policy_error)
    if password != password_confirmation:
        raise ValueError("Password confirmation does not match.")
    normalized = normalize_email(email)
    existing = session.scalar(select(User).where(User.email == normalized))
    if existing is not None:
        raise ValueError("An account is already registered with this email.")
    user = User(
        id=uuid.uuid4(),
        email=normalized,
        display_name=display_name.strip(),
        password_hash=hash_password(password),
        status="pending_approval",
        password_changed_at=datetime.now(UTC),
        must_change_password=False,
    )
    session.add(user)
    session.flush()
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
        return None
    if not verify_password(user.password_hash, password):
        return None
    if user.status != "active":
        return None
    user.last_login_at = datetime.now(UTC)
    return user


def effective_access(
    session: Session,
    user: User,
) -> tuple[list[uuid.UUID], list[uuid.UUID], list[str], list[str]]:
    assignments = list(
        session.scalars(
            select(UserRoleAssignment).where(
                UserRoleAssignment.user_id == user.id,
                UserRoleAssignment.revoked_at.is_(None),
            )
        )
    )
    roles: list[str] = []
    permissions: set[str] = set()
    organization_ids: set[uuid.UUID] = set()
    facility_ids: set[uuid.UUID] = set()
    for assignment in assignments:
        role = session.get(Role, assignment.role_id)
        if role is None:
            continue
        roles.append(role.code)
        permissions.update(ROLE_PERMISSIONS.get(role.code, ()))
        if assignment.organization_id is not None:
            organization_ids.add(assignment.organization_id)
        if assignment.facility_id is not None:
            facility_ids.add(assignment.facility_id)
    memberships = list(
        session.scalars(
            select(UserFacilityMembership).where(
                UserFacilityMembership.user_id == user.id,
                UserFacilityMembership.status == "active",
            )
        )
    )
    for membership in memberships:
        organization_ids.add(membership.organization_id)
        facility_ids.add(membership.facility_id)
    return (
        sorted(organization_ids, key=str),
        sorted(facility_ids, key=str),
        sorted(set(roles)),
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


def session_items(session: Session, user: User) -> list[AuthSessionOut]:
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
            created_at=record.created_at,
            last_seen_at=record.last_seen_at,
            idle_expires_at=record.idle_expires_at,
            absolute_expires_at=record.absolute_expires_at,
            user_agent_summary=record.user_agent_summary,
        )
        for record in records
    ]


def change_password(
    session: Session,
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
