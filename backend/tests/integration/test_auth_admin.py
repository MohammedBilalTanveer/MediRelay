"""Administrator activation, rejection and revocation, login rate limits and facility scope."""

# ruff: noqa: F811, F401
from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.deps import require_api_access, require_session_cookie
from app.core.config import Settings
from app.core.passwords import hash_password
from app.db.session import Database
from app.main import create_app
from app.models.identity import Organization, Role, User, UserFacilityMembership, UserRoleAssignment
from app.models.identity import Session as UserSession
from app.models.reference import Facility
from app.models.workflow import AuditLog
from app.seed.loader import load_seed
from tests.integration.auth_support import APP_PASSWORD, auth_client, auth_database


def test_system_admin_activates_signup_with_one_scoped_role(
    auth_client: TestClient,
    auth_database: Database,
) -> None:
    with auth_database.session() as session:
        load_seed(session, date(2026, 12, 7))
        organization = session.scalar(select(Organization))
        system_admin = session.scalar(select(Role).where(Role.code == "system_admin"))
        assert organization is not None and system_admin is not None
        admin = User(
            id=uuid.uuid4(),
            email=f"access-admin-{uuid.uuid4().hex}@example.com",
            display_name="Access Administrator",
            password_hash=hash_password(APP_PASSWORD),
            status="active",
        )
        pending = User(
            id=uuid.uuid4(),
            email=f"pending-activation-{uuid.uuid4().hex}@example.com",
            display_name="Pending Activation",
            password_hash=hash_password(APP_PASSWORD),
            status="pending_approval",
        )
        session.add_all([admin, pending])
        session.flush()
        session.add(
            UserRoleAssignment(
                id=uuid.uuid4(),
                user_id=admin.id,
                role_id=system_admin.id,
                organization_id=None,
                facility_id=None,
                assigned_by=None,
                assigned_at=datetime.now(UTC),
            )
        )
        session.commit()
        admin_email = admin.email
        pending_id = pending.id

    login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": admin_email, "password": APP_PASSWORD},
    )
    assert login.status_code == 200
    response = auth_client.post(
        f"/api/v1/admin/users/{pending_id}/activate",
        json={
            "reason": "Verified by organization administration",
            "role_code": "viewer",
            "organization_id": str(organization.id),
            "facility_id": None,
            "facility_ids": [],
        },
        headers={"X-CSRF-Token": login.json()["csrf_token"]},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "active"
    assert response.json()["role_code"] == "viewer"
    assert response.json()["role_organization_id"] == str(organization.id)

    with auth_database.session() as session:
        active_assignments = list(
            session.scalars(
                select(UserRoleAssignment).where(
                    UserRoleAssignment.user_id == pending_id,
                    UserRoleAssignment.revoked_at.is_(None),
                )
            )
        )
        assert len(active_assignments) == 1


def test_system_admin_rejects_pending_signup_and_audits_decision(
    auth_client: TestClient,
    auth_database: Database,
) -> None:
    with auth_database.session() as session:
        load_seed(session, date(2026, 12, 7))
        role = session.scalar(select(Role).where(Role.code == "system_admin"))
        assert role is not None
        admin = User(
            id=uuid.uuid4(),
            email=f"reject-admin-{uuid.uuid4().hex}@example.com",
            display_name="Reject Administrator",
            password_hash=hash_password(APP_PASSWORD),
            status="active",
        )
        pending = User(
            id=uuid.uuid4(),
            email=f"pending-reject-{uuid.uuid4().hex}@example.com",
            display_name="Pending Rejection",
            password_hash=hash_password(APP_PASSWORD),
            status="pending_approval",
        )
        session.add_all((admin, pending))
        session.flush()
        session.add(
            UserRoleAssignment(
                id=uuid.uuid4(),
                user_id=admin.id,
                role_id=role.id,
                organization_id=None,
                facility_id=None,
                assigned_by=None,
                assigned_at=datetime.now(UTC),
            )
        )
        session.commit()
        admin_email = admin.email
        pending_id = pending.id

    login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": admin_email, "password": APP_PASSWORD},
    )
    assert login.status_code == 200
    response = auth_client.post(
        f"/api/v1/admin/users/{pending_id}/reject",
        json={"reason": "Signup could not be verified"},
        headers={"X-CSRF-Token": login.json()["csrf_token"]},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "deactivated"
    assert response.json()["role_code"] is None
    with auth_database.session() as session:
        event = session.scalar(
            select(AuditLog).where(
                AuditLog.action == "USER_SIGNUP_REJECTED",
                AuditLog.entity_id == pending_id,
            )
        )
        assert event is not None
        assert event.actor_user_id is not None
        assert event.reason == "Signup could not be verified"


def test_system_admin_role_revocation_revokes_memberships_and_sessions(
    auth_client: TestClient,
    auth_database: Database,
) -> None:
    with auth_database.session() as session:
        load_seed(session, date(2026, 12, 7))
        organization = session.scalar(select(Organization))
        admin_role = session.scalar(select(Role).where(Role.code == "system_admin"))
        viewer_role = session.scalar(select(Role).where(Role.code == "viewer"))
        facility = session.scalar(select(Facility))
        assert organization is not None
        assert admin_role is not None and viewer_role is not None and facility is not None
        admin = User(
            id=uuid.uuid4(),
            email=f"revoke-admin-{uuid.uuid4().hex}@example.com",
            display_name="Role Administrator",
            password_hash=hash_password(APP_PASSWORD),
            status="active",
        )
        target = User(
            id=uuid.uuid4(),
            email=f"revoke-target-{uuid.uuid4().hex}@example.com",
            display_name="Role Revocation Target",
            password_hash=hash_password(APP_PASSWORD),
            status="active",
        )
        session.add_all((admin, target))
        session.flush()
        session.add_all(
            (
                UserRoleAssignment(
                    id=uuid.uuid4(),
                    user_id=admin.id,
                    role_id=admin_role.id,
                    organization_id=None,
                    facility_id=None,
                    assigned_by=None,
                    assigned_at=datetime.now(UTC),
                ),
                UserRoleAssignment(
                    id=uuid.uuid4(),
                    user_id=target.id,
                    role_id=viewer_role.id,
                    organization_id=organization.id,
                    facility_id=None,
                    assigned_by=admin.id,
                    assigned_at=datetime.now(UTC),
                ),
                UserFacilityMembership(
                    id=uuid.uuid4(),
                    user_id=target.id,
                    organization_id=organization.id,
                    facility_id=facility.id,
                    status="active",
                ),
            )
        )
        session.commit()
        admin_email = admin.email
        target_email = target.email
        target_id = target.id

    target_client = TestClient(auth_client.app)
    target_login = target_client.post(
        "/api/v1/auth/login",
        json={"email": target_email, "password": APP_PASSWORD},
    )
    assert target_login.status_code == 200
    admin_login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": admin_email, "password": APP_PASSWORD},
    )
    assert admin_login.status_code == 200
    response = auth_client.post(
        f"/api/v1/admin/users/{target_id}/role/revoke",
        json={"reason": "Access is no longer required"},
        headers={"X-CSRF-Token": admin_login.json()["csrf_token"]},
    )

    assert response.status_code == 200
    assert response.json()["role_code"] is None
    assert target_client.get("/api/v1/auth/me").status_code == 401
    with auth_database.session() as session:
        assignment = session.scalar(
            select(UserRoleAssignment).where(
                UserRoleAssignment.user_id == target_id,
                UserRoleAssignment.revoked_at.is_(None),
            )
        )
        membership = session.scalar(
            select(UserFacilityMembership).where(
                UserFacilityMembership.user_id == target_id,
                UserFacilityMembership.status == "active",
            )
        )
        session_record = session.scalar(select(UserSession).where(UserSession.user_id == target_id))
        event = session.scalar(
            select(AuditLog).where(
                AuditLog.action == "USER_ROLE_REVOKED",
                AuditLog.entity_id == target_id,
            )
        )
        assert assignment is None
        assert membership is None
        assert session_record is not None and session_record.revoked_at is not None
        assert event is not None
        assert event.reason == "Access is no longer required"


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
    app.dependency_overrides[require_session_cookie] = lambda: None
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
