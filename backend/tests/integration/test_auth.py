"""Signup, login, session and pending-account integration tests."""

# ruff: noqa: F811, F401
from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings
from app.core.passwords import hash_password
from app.db.session import Database
from app.main import create_app
from app.models.identity import Organization, Role, User, UserRoleAssignment
from app.seed.loader import load_seed
from tests.integration.auth_support import APP_PASSWORD, auth_client, auth_database


def test_signup_pending_then_login_and_logout(
    auth_client: TestClient, auth_database: Database
) -> None:
    email = f"operator-{uuid.uuid4().hex}@example.com"
    signup = auth_client.post(
        "/api/v1/auth/signup",
        json={
            "display_name": "Test Operator",
            "email": email.upper(),
            "password": APP_PASSWORD,
            "password_confirmation": APP_PASSWORD,
        },
    )
    assert signup.status_code == 202
    assert signup.json() == {"status": "request_received"}

    duplicate_signup = auth_client.post(
        "/api/v1/auth/signup",
        json={
            "display_name": "Different Name",
            "email": email,
            "password": APP_PASSWORD,
            "password_confirmation": APP_PASSWORD,
        },
    )
    assert duplicate_signup.status_code == 202
    assert duplicate_signup.json() == signup.json()

    pending_login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": APP_PASSWORD},
    )
    assert pending_login.status_code == 401
    assert pending_login.json()["error"]["code"] == "INVALID_CREDENTIALS"

    with auth_database.session() as session:
        user = session.scalar(select(User).where(User.email == email))
        assert user is not None
        user.status = "active"
        session.commit()

    login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": APP_PASSWORD},
    )
    assert login.status_code == 200
    me = login.json()
    assert me["user"]["email"] == email
    assert me["csrf_token"]

    first_me = auth_client.get("/api/v1/auth/me")
    second_me = auth_client.get("/api/v1/auth/me")
    assert first_me.json()["csrf_token"] == me["csrf_token"]
    assert second_me.json()["csrf_token"] == me["csrf_token"]

    csrf = auth_client.get("/api/v1/auth/csrf")
    assert csrf.status_code == 200
    csrf_token = csrf.json()["csrf_token"]

    logout = auth_client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert logout.status_code == 200
    assert auth_client.get("/api/v1/auth/me").status_code == 401


def test_live_data_mode_allows_pending_account_signup(
    auth_database: Database,
    test_database_url: str,
) -> None:
    email = f"live-pending-{uuid.uuid4().hex}@example.com"
    settings = Settings(
        _env_file=None,
        app_env="test",
        app_data_mode="live",
        app_mode="live",
        database_url=test_database_url,
    )
    client = TestClient(create_app(settings, database=auth_database))
    response = client.post(
        "/api/v1/auth/signup",
        json={
            "display_name": "Live Pending Operator",
            "email": email,
            "password": APP_PASSWORD,
            "password_confirmation": APP_PASSWORD,
        },
    )
    assert response.status_code == 202
    assert response.json() == {"status": "request_received"}


def test_synthetic_operational_api_requires_session_and_reports_current_session(
    auth_client: TestClient,
    auth_database: Database,
) -> None:
    with auth_database.session() as session:
        load_seed(session, date(2026, 12, 7))
        organization = session.scalar(select(Organization))
        role = session.scalar(select(Role).where(Role.code == "system_admin"))
        assert organization is not None and role is not None
        user = User(
            id=uuid.uuid4(),
            email=f"synthetic-admin-{uuid.uuid4().hex}@example.com",
            display_name="Synthetic Administrator",
            password_hash=hash_password(APP_PASSWORD),
            status="active",
        )
        session.add(user)
        session.flush()
        session.add(
            UserRoleAssignment(
                id=uuid.uuid4(),
                user_id=user.id,
                role_id=role.id,
                organization_id=organization.id,
                facility_id=None,
                assigned_by=None,
                assigned_at=datetime.now(UTC),
            )
        )
        session.commit()
        email = user.email

    anonymous = TestClient(auth_client.app)
    assert anonymous.get("/api/v1/meta").status_code == 200
    unauthorized = anonymous.get("/api/v1/facilities")
    assert unauthorized.status_code == 401
    assert unauthorized.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"

    login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": APP_PASSWORD},
    )
    assert login.status_code == 200
    assert auth_client.get("/api/v1/facilities").status_code == 200
    sessions = auth_client.get("/api/v1/auth/sessions")
    assert sessions.status_code == 200
    assert len(sessions.json()["items"]) == 1
    assert sessions.json()["items"][0]["is_current"] is True
    reset_without_csrf = auth_client.post(
        "/api/v1/demo/reset",
        json={"confirm": "RESET_DEMO_DATA"},
    )
    assert reset_without_csrf.status_code == 403
    assert reset_without_csrf.json()["error"]["code"] == "CSRF_VALIDATION_FAILED"
    reset = auth_client.post(
        "/api/v1/demo/reset",
        json={"confirm": "RESET_DEMO_DATA"},
        headers={"X-CSRF-Token": login.json()["csrf_token"]},
    )
    assert reset.status_code == 200


def test_temporary_password_blocks_operations_until_changed(
    auth_client: TestClient,
    auth_database: Database,
) -> None:
    with auth_database.session() as session:
        load_seed(session, date(2026, 12, 7))
        role = session.scalar(select(Role).where(Role.code == "system_admin"))
        assert role is not None
        user = User(
            id=uuid.uuid4(),
            email=f"temp-password-{uuid.uuid4().hex}@example.com",
            display_name="Temporary Password Administrator",
            password_hash=hash_password(APP_PASSWORD),
            status="active",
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
        email = user.email

    login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": APP_PASSWORD},
    )
    assert login.status_code == 200
    blocked = auth_client.get("/api/v1/facilities")
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "PERMISSION_DENIED"

    changed = auth_client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": APP_PASSWORD,
            "new_password": "Another secure account passphrase",
        },
        headers={"X-CSRF-Token": login.json()["csrf_token"]},
    )
    assert changed.status_code == 200
    assert auth_client.get("/api/v1/facilities").status_code == 200
