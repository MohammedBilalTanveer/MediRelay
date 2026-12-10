"""Account lifecycle, session invalidation, CSRF and administrator scope (D-070, D-071, D-075).

Each test provisions its own uniquely named accounts in the disposable `_test` database, so the
tests are independent of each other and of the demo seed's operational rows.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from app.core.actors import ActorContext
from app.core.config import Settings
from app.core.passwords import hash_password
from app.db.session import Database
from app.main import create_app
from app.models.identity import (
    Organization,
    Role,
    User,
    UserFacilityMembership,
    UserRoleAssignment,
)
from app.models.identity import Session as UserSession
from app.models.reference import Facility
from app.models.workflow import AuditLog
from app.schemas.admin_users import AdminUserOut
from app.seed.loader import load_seed
from app.services import admin_users
from tests.integration.conftest import alembic_config

PASSWORD = "A very secure account passphrase"
TRUSTED_ORIGIN = "http://localhost:5173"
AUDIT_ACTIONS = {"suspend": "USER_SUSPENDED", "deactivate": "USER_DEACTIVATED"}


@dataclass(frozen=True)
class Account:
    id: uuid.UUID
    email: str


@pytest.fixture(scope="module")
def lifecycle_database(test_database_url: str) -> Iterator[Database]:
    command.upgrade(alembic_config(test_database_url), "head")
    db = Database(test_database_url)
    with db.session() as session:
        load_seed(session, date(2026, 12, 7))
    yield db
    db.dispose()


@pytest.fixture
def app_settings(test_database_url: str) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        app_data_mode="synthetic",
        app_mode="demo",
        app_business_date="2026-12-07",
        database_url=test_database_url,
        cors_origins=[TRUSTED_ORIGIN],
        csrf_trusted_origins=[TRUSTED_ORIGIN],
    )


def _client(app_settings: Settings, lifecycle_database: Database) -> TestClient:
    return TestClient(create_app(app_settings, database=lifecycle_database))


def _seed_organization(lifecycle_database: Database) -> tuple[uuid.UUID, uuid.UUID]:
    with lifecycle_database.session() as session:
        organization = session.scalar(select(Organization).order_by(Organization.code))
        facility = session.scalar(
            select(Facility).where(Facility.organization_id == organization.id)  # type: ignore[union-attr]
        )
        assert organization is not None and facility is not None
        return organization.id, facility.id


def _other_organization(lifecycle_database: Database) -> uuid.UUID:
    with lifecycle_database.session() as session:
        organization = Organization(
            id=uuid.uuid4(),
            code=f"OTHER-{uuid.uuid4().hex[:8]}",
            name="Other synthetic organization",
            status="active",
        )
        session.add(organization)
        session.commit()
        return organization.id


def _account(
    lifecycle_database: Database,
    role_code: str,
    *,
    organization_id: uuid.UUID | None,
    label: str,
) -> Account:
    with lifecycle_database.session() as session:
        role = session.scalar(select(Role).where(Role.code == role_code))
        assert role is not None
        user = User(
            id=uuid.uuid4(),
            email=f"{label}-{uuid.uuid4().hex}@example.com",
            display_name=label.replace("-", " ").title(),
            password_hash=hash_password(PASSWORD),
            status="active",
        )
        session.add(user)
        session.flush()
        session.add(
            UserRoleAssignment(
                id=uuid.uuid4(),
                user_id=user.id,
                role_id=role.id,
                organization_id=organization_id,
                facility_id=None,
                assigned_by=None,
                assigned_at=datetime.now(UTC),
            )
        )
        session.commit()
        return Account(user.id, user.email)


def _login(client: TestClient, account: Account, password: str = PASSWORD) -> str:
    response = client.post(
        "/api/v1/auth/login", json={"email": account.email, "password": password}
    )
    assert response.status_code == 200, response.text
    token: str = response.json()["csrf_token"]
    return token


def _admin_post(client: TestClient, csrf: str, path: str, reason: str) -> int:
    response = client.post(
        path,
        json={"reason": reason},
        headers={"X-CSRF-Token": csrf, "Origin": TRUSTED_ORIGIN},
    )
    return response.status_code


def _listed_user_ids(client: TestClient) -> set[str]:
    ids: set[str] = set()
    page = 1
    while True:
        response = client.get(f"/api/v1/admin/users?status=active&page={page}&page_size=100")
        assert response.status_code == 200, response.text
        body = response.json()
        ids.update(item["id"] for item in body["items"])
        if page * body["page_size"] >= body["total"]:
            return ids
        page += 1


@pytest.mark.parametrize("action", ["suspend", "deactivate"])
def test_disabling_an_account_ends_its_existing_sessions(
    lifecycle_database: Database, app_settings: Settings, action: str
) -> None:
    admin = _account(
        lifecycle_database, "system_admin", organization_id=None, label="lifecycle-admin"
    )
    organization_id, _ = _seed_organization(lifecycle_database)
    target = _account(
        lifecycle_database, "viewer", organization_id=organization_id, label="lifecycle-user"
    )
    admin_client, target_client = (
        _client(app_settings, lifecycle_database),
        _client(app_settings, lifecycle_database),
    )
    csrf = _login(admin_client, admin)
    _login(target_client, target)
    assert target_client.get("/api/v1/facilities").status_code == 200

    status = _admin_post(
        admin_client, csrf, f"/api/v1/admin/users/{target.id}/{action}", "Access review outcome"
    )

    assert status == 200
    assert target_client.get("/api/v1/facilities").status_code == 401
    assert target_client.get("/api/v1/auth/me").status_code == 401
    relogin = target_client.post(
        "/api/v1/auth/login", json={"email": target.email, "password": PASSWORD}
    )
    assert relogin.status_code == 401
    with lifecycle_database.session() as session:
        sessions = session.scalars(
            select(UserSession).where(UserSession.user_id == target.id)
        ).all()
        assert sessions and all(record.revoked_at is not None for record in sessions)
        event = session.scalar(
            select(AuditLog).where(
                AuditLog.entity_id == target.id, AuditLog.action == AUDIT_ACTIONS[action]
            )
        )
        assert event is not None and event.reason == "Access review outcome"


def test_password_reset_ends_sessions_and_forces_a_password_change(
    lifecycle_database: Database, app_settings: Settings
) -> None:
    admin = _account(lifecycle_database, "system_admin", organization_id=None, label="reset-admin")
    organization_id, _ = _seed_organization(lifecycle_database)
    target = _account(
        lifecycle_database, "viewer", organization_id=organization_id, label="reset-user"
    )
    admin_client, target_client = (
        _client(app_settings, lifecycle_database),
        _client(app_settings, lifecycle_database),
    )
    csrf = _login(admin_client, admin)
    _login(target_client, target)

    response = admin_client.post(
        f"/api/v1/admin/users/{target.id}/password-reset",
        json={"reason": "User lost access to their password"},
        headers={"X-CSRF-Token": csrf, "Origin": TRUSTED_ORIGIN},
    )

    assert response.status_code == 200
    temporary = response.json()["temporary_password"]
    assert target_client.get("/api/v1/auth/me").status_code == 401
    assert (
        target_client.post(
            "/api/v1/auth/login", json={"email": target.email, "password": PASSWORD}
        ).status_code
        == 401
    )
    _login(target_client, target, temporary)
    blocked = target_client.get("/api/v1/facilities")
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "PERMISSION_DENIED"
    with lifecycle_database.session() as session:
        event = session.scalar(
            select(AuditLog).where(
                AuditLog.entity_id == target.id, AuditLog.action == "USER_PASSWORD_RESET"
            )
        )
        assert event is not None
        assert temporary not in str(event.after_state) and temporary not in str(event.reason)


def test_unsafe_requests_need_the_session_csrf_token_and_a_trusted_origin(
    lifecycle_database: Database, app_settings: Settings
) -> None:
    admin = _account(lifecycle_database, "system_admin", organization_id=None, label="csrf-admin")
    organization_id, _ = _seed_organization(lifecycle_database)
    target = _account(
        lifecycle_database, "viewer", organization_id=organization_id, label="csrf-target"
    )
    client = _client(app_settings, lifecycle_database)
    csrf = _login(client, admin)
    path = f"/api/v1/admin/users/{target.id}/suspend"
    body = {"reason": "Should never be applied"}

    missing = client.post(path, json=body, headers={"Origin": TRUSTED_ORIGIN})
    wrong = client.post(
        path, json=body, headers={"X-CSRF-Token": csrf + "x", "Origin": TRUSTED_ORIGIN}
    )
    foreign = client.post(
        path, json=body, headers={"X-CSRF-Token": csrf, "Origin": "https://attacker.example"}
    )

    for response in (missing, wrong, foreign):
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "CSRF_VALIDATION_FAILED"
    with lifecycle_database.session() as session:
        user = session.get(User, target.id)
        assert user is not None and user.status == "active"


def test_organization_admin_cannot_manage_peer_or_superior_administrators(
    lifecycle_database: Database, app_settings: Settings
) -> None:
    organization_id, _ = _seed_organization(lifecycle_database)
    actor = _account(
        lifecycle_database,
        "organization_admin",
        organization_id=organization_id,
        label="org-admin-a",
    )
    peer = _account(
        lifecycle_database,
        "organization_admin",
        organization_id=organization_id,
        label="org-admin-b",
    )
    operator = _account(
        lifecycle_database, "viewer", organization_id=organization_id, label="org-viewer"
    )
    client = _client(app_settings, lifecycle_database)
    csrf = _login(client, actor)

    listed_ids = _listed_user_ids(client)
    assert str(operator.id) in listed_ids
    assert str(peer.id) not in listed_ids
    assert client.get(f"/api/v1/admin/users/{peer.id}").status_code == 404

    for action in ("password-reset", "suspend", "deactivate", "role/revoke"):
        status = _admin_post(
            client, csrf, f"/api/v1/admin/users/{peer.id}/{action}", "Peer takeover attempt"
        )
        assert status == 404, action
    with lifecycle_database.session() as session:
        stored = session.get(User, peer.id)
        assert stored is not None and stored.status == "active"
        assert not stored.must_change_password

    allowed = client.post(
        f"/api/v1/admin/users/{operator.id}/password-reset",
        json={"reason": "Operator requested a reset"},
        headers={"X-CSRF-Token": csrf, "Origin": TRUSTED_ORIGIN},
    )
    assert allowed.status_code == 200


def test_organization_admin_cannot_reach_accounts_in_another_organization(
    lifecycle_database: Database, app_settings: Settings
) -> None:
    organization_id, _ = _seed_organization(lifecycle_database)
    actor = _account(
        lifecycle_database,
        "organization_admin",
        organization_id=organization_id,
        label="org-admin-scope",
    )
    outsider = _account(
        lifecycle_database,
        "viewer",
        organization_id=_other_organization(lifecycle_database),
        label="outsider",
    )
    client = _client(app_settings, lifecycle_database)
    csrf = _login(client, actor)

    assert client.get(f"/api/v1/admin/users/{outsider.id}").status_code == 404
    status = _admin_post(
        client, csrf, f"/api/v1/admin/users/{outsider.id}/suspend", "Cross-organization attempt"
    )
    assert status == 404
    options = client.get("/api/v1/admin/users/access-options").json()
    assert {org["id"] for org in options["organizations"]} == {str(organization_id)}
    assert "system_admin" not in options["role_codes"]
    assert "organization_admin" not in options["role_codes"]


def test_admin_user_list_batches_access_lookups_per_page(lifecycle_database: Database) -> None:
    organization_id, facility_id = _seed_organization(lifecycle_database)
    accounts = [
        _account(lifecycle_database, "viewer", organization_id=organization_id, label=f"page-{n}")
        for n in range(10)
    ]
    with lifecycle_database.session() as session:
        session.add(
            UserFacilityMembership(
                id=uuid.uuid4(),
                user_id=accounts[0].id,
                organization_id=organization_id,
                facility_id=facility_id,
                status="active",
            )
        )
        session.commit()

    actor = ActorContext(
        user_id=uuid.uuid4(),
        display_name="System admin",
        role_code="system_admin",
        organization_ids=frozenset(),
        facility_ids=frozenset(),
    )
    statements: list[str] = []

    def count(*args: object) -> None:
        statements.append(str(args[2]))

    def listed(page_size: int) -> list[AdminUserOut]:
        statements.clear()
        with lifecycle_database.session() as session:
            event.listen(lifecycle_database.engine, "before_cursor_execute", count)
            try:
                rows, _ = admin_users.list_users(
                    session, actor, offset=0, page_size=page_size, status=None
                )
            finally:
                event.remove(lifecycle_database.engine, "before_cursor_execute", count)
        return rows

    small_page = listed(5)
    small_page_queries = len(statements)
    full_page = listed(10)
    assert len(statements) == small_page_queries  # independent of the page size
    assert len(full_page) == 10 and full_page[:5] == small_page

    with lifecycle_database.session() as session:
        for row in full_page:
            user = session.get(User, row.id)
            assert user is not None
            assert row == admin_users.admin_user_out(session, user)
    member = next(row for row in full_page if row.id == accounts[0].id)
    assert member.facility_ids == [facility_id]
    assert member.role_code == "viewer"
