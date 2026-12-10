"""Create temporary Playwright operators for the isolated E2E test database."""

from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.passwords import hash_password, normalize_email, validate_password
from app.db.session import Database
from app.models.identity import Role, User, UserRoleAssignment


def _require_isolated_test_database(settings: Settings) -> None:
    if (
        settings.app_env != "test"
        or settings.app_data_mode != "synthetic"
        or settings.app_mode != "demo"
        or not (urlsplit(settings.database_url).path.rsplit("/", 1)[-1].endswith("_test"))
    ):
        raise RuntimeError(
            "E2E administrator provisioning requires test, synthetic demo mode "
            "and a _test database."
        )


def _accounts_from_environment() -> list[tuple[str, str, str]]:
    account_specs = (
        ("E2E_ADMIN_EMAIL", "E2E_ADMIN_PASSWORD", "Playwright Test Administrator"),
        ("E2E_REVIEWER_EMAIL", "E2E_REVIEWER_PASSWORD", "Playwright Test Reviewer"),
    )
    accounts: list[tuple[str, str, str]] = []
    seen_emails: set[str] = set()
    for email_variable, password_variable, display_name in account_specs:
        email = normalize_email(os.environ.get(email_variable, ""))
        password = os.environ.get(password_variable, "")
        if not email or not password:
            raise RuntimeError(f"{email_variable} and {password_variable} must be set.")
        if len(email) > 254:
            raise RuntimeError(f"{email_variable} exceeds the supported email length.")
        if email in seen_emails:
            raise RuntimeError("E2E administrator and reviewer emails must be different.")
        policy_error = validate_password(password)
        if policy_error:
            raise RuntimeError(f"{password_variable} does not meet policy: {policy_error}")
        accounts.append((email, password, display_name))
        seen_emails.add(email)
    return accounts


def _admin_role_for_empty_database(session: Session, emails: list[str]) -> Role:
    """The system_admin role, provided no E2E account or active administrator exists yet."""
    role = session.scalar(select(Role).where(Role.code == "system_admin").with_for_update())
    if role is None:
        raise RuntimeError("The system_admin role is missing; run migrations first.")
    if session.scalar(select(User.id).where(User.email.in_(emails)).limit(1)) is not None:
        raise RuntimeError("An E2E administrator or reviewer email is already registered.")
    active_admin = session.scalar(
        select(User.id)
        .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
        .join(Role, Role.id == UserRoleAssignment.role_id)
        .where(
            Role.code == "system_admin",
            User.status == "active",
            UserRoleAssignment.revoked_at.is_(None),
        )
    )
    if active_admin is not None:
        raise RuntimeError("An active system administrator already exists in the test database.")
    return role


def _create_accounts(session: Session, role: Role, accounts: list[tuple[str, str, str]]) -> None:
    for email, password, display_name in accounts:
        user = User(
            id=uuid.uuid4(),
            email=email,
            display_name=display_name,
            password_hash=hash_password(password),
            status="active",
            password_changed_at=datetime.now(UTC),
            must_change_password=False,
        )
        session.add(user)
        session.flush()
        session.add(
            UserRoleAssignment(
                id=uuid.uuid4(),
                user_id=user.id,
                role_id=role.id,
                organization_id=None,
                facility_id=None,
                assigned_by=None,
                assigned_at=datetime.now(UTC),
            )
        )


def main() -> int:
    settings = get_settings()
    _require_isolated_test_database(settings)
    accounts = _accounts_from_environment()
    database = Database(
        settings.database_url,
        connect_timeout_seconds=settings.database_connect_timeout_seconds,
    )
    try:
        with database.session() as session:
            role = _admin_role_for_empty_database(session, [email for email, _, _ in accounts])
            _create_accounts(session, role, accounts)
            session.commit()
    finally:
        database.dispose()

    print("Provisioned temporary E2E operators in the isolated test database.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
