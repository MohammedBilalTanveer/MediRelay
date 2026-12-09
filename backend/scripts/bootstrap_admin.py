"""Secure one-time first-administrator bootstrap."""

from __future__ import annotations

import argparse
import getpass
import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.config import get_settings
from app.core.passwords import hash_password, normalize_email, validate_password
from app.db.session import Database
from app.models.identity import Organization, Role, User, UserRoleAssignment


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--display-name", default="System Administrator")
    parser.add_argument("--email")
    args = parser.parse_args()

    settings = get_settings()
    if not settings.allow_admin_bootstrap:
        print("Refusing bootstrap: set ALLOW_ADMIN_BOOTSTRAP=true for this one-time command.")
        return 2
    if settings.app_data_mode not in {"synthetic", "live"}:
        print("Refusing bootstrap: unsupported APP_DATA_MODE.")
        return 2
    display_name = " ".join(args.display_name.split())
    if not 2 <= len(display_name) <= 100:
        print("Refusing bootstrap: display name must be between 2 and 100 characters.")
        return 2
    email = normalize_email(args.email or input("Administrator email: ").strip())
    password = getpass.getpass("Temporary administrator password: ")
    policy_error = validate_password(password)
    if policy_error:
        print(policy_error)
        return 2

    database = Database(
        settings.database_url,
        connect_timeout_seconds=settings.database_connect_timeout_seconds,
    )
    try:
        with database.session() as session:
            role = session.scalar(select(Role).where(Role.code == "system_admin").with_for_update())
            if role is None:
                print("Refusing bootstrap: system_admin role is missing.")
                return 2
            active_admin = session.scalar(
                select(User)
                .join(
                    UserRoleAssignment,
                    UserRoleAssignment.user_id == User.id,
                )
                .join(Role, Role.id == UserRoleAssignment.role_id)
                .where(
                    Role.code == "system_admin",
                    User.status == "active",
                    UserRoleAssignment.revoked_at.is_(None),
                )
            )
            if active_admin is not None:
                print("Refusing bootstrap: an active system administrator exists.")
                return 2
            existing = session.scalar(select(User).where(User.email == email))
            if existing is not None:
                print("Refusing bootstrap: an account already exists for this email.")
                return 2
            organization = session.scalar(select(Organization).limit(1))
            if organization is None:
                print("Refusing bootstrap: organization is missing.")
                return 2
            user = User(
                id=uuid.uuid4(),
                email=email,
                display_name=display_name,
                password_hash=hash_password(password),
                status="active",
                password_changed_at=None,
                must_change_password=True,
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
            session.commit()
    finally:
        database.dispose()
    print(
        f"Created the first {settings.app_data_mode} system administrator; "
        "password change is required."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
