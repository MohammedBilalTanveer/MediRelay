"""Signup, login, session and pending-account integration tests."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.deps import require_api_access
from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
from app.models.identity import Organization, User, UserFacilityMembership
from app.models.reference import Facility
from app.seed.loader import load_seed
from tests.integration.conftest import alembic_config

APP_PASSWORD = "A very secure account passphrase"


@pytest.fixture(scope="module")
def auth_database(test_database_url: str) -> Iterator[Database]:
    command.upgrade(alembic_config(test_database_url), "head")
    database = Database(test_database_url)
    yield database
    database.dispose()


@pytest.fixture
def auth_client(auth_database: Database, test_database_url: str) -> TestClient:
    settings = Settings(
        _env_file=None,
        app_env="test",
        app_data_mode="synthetic",
        app_mode="demo",
        app_business_date="2026-12-07",
        database_url=test_database_url,
        cors_origins=["http://localhost:5173"],
    )
    return TestClient(create_app(settings, database=auth_database))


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
    assert signup.status_code == 200
    assert signup.json()["status"] == "pending_approval"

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
    assert response.status_code == 200
    assert response.json()["status"] == "pending_approval"


def test_login_rate_limit_is_keyed_to_account_and_client(
    auth_database: Database,
    test_database_url: str,
) -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        app_data_mode="synthetic",
        app_mode="demo",
        database_url=test_database_url,
        auth_login_limit=1,
        auth_login_window_seconds=300,
    )
    client = TestClient(create_app(settings, database=auth_database))
    request_body = {"email": "unknown@example.com", "password": APP_PASSWORD}
    first = client.post("/api/v1/auth/login", json=request_body)
    second = client.post("/api/v1/auth/login", json=request_body)
    assert first.status_code == 401
    assert second.status_code == 429


def test_facility_reads_are_limited_to_assigned_scope(
    auth_database: Database,
    test_database_url: str,
) -> None:
    import uuid
    from decimal import Decimal
    from types import SimpleNamespace

    allowed_id, other_id = uuid.uuid4(), uuid.uuid4()
    organization_id = uuid.UUID("6f0d54a7-5a11-4a78-a8c5-1ec1bb9b5d31")
    with auth_database.session() as session:
        for facility_id, code in ((allowed_id, "SCOPE-A"), (other_id, "SCOPE-B")):
            session.add(
                Facility(
                    id=facility_id,
                    organization_id=organization_id,
                    code=code,
                    name=f"Scope facility {code}",
                    facility_type="district_hospital",
                    region="Synthetic test",
                    latitude=Decimal("1.0"),
                    longitude=Decimal("1.0"),
                    priority_tier=2,
                    has_cold_chain_storage=False,
                    status="active",
                )
            )
        session.commit()

    settings = Settings(
        _env_file=None,
        app_env="test",
        app_data_mode="live",
        app_mode="live",
        database_url=test_database_url,
    )
    app = create_app(settings, database=auth_database)
    app.dependency_overrides[require_api_access] = lambda: SimpleNamespace(
        permissions=frozenset({"facility.read"}),
        roles=frozenset({"viewer"}),
        organization_ids=frozenset(),
        facility_ids=frozenset({allowed_id}),
    )
    client = TestClient(app)
    listed = client.get("/api/v1/facilities")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == str(allowed_id)
    hidden = client.get(f"/api/v1/facilities/{other_id}")
    assert hidden.status_code == 403
    assert hidden.json()["error"]["code"] == "FACILITY_SCOPE_VIOLATION"

    with auth_database.session() as session:
        session.delete(session.get(Facility, allowed_id))
        session.delete(session.get(Facility, other_id))
        session.commit()


def test_demo_seed_preserves_user_facility_memberships(auth_database: Database) -> None:
    with auth_database.session() as session:
        load_seed(session, date(2026, 12, 7))
        facility = session.scalar(select(Facility))
        organization = session.scalar(select(Organization))
        assert facility is not None
        assert organization is not None

        user = User(
            id=uuid.uuid4(),
            email=f"seed-scope-{uuid.uuid4().hex}@example.com",
            display_name="Seed Scope Test",
            password_hash="test-only",
            status="active",
        )
        membership = UserFacilityMembership(
            id=uuid.uuid4(),
            user_id=user.id,
            organization_id=organization.id,
            facility_id=facility.id,
            status="active",
        )
        session.add_all((user, membership))
        session.commit()

    with auth_database.session() as session:
        load_seed(session, date(2026, 12, 7))
        retained = session.get(UserFacilityMembership, membership.id)
        assert retained is not None
        assert retained.facility_id == facility.id
