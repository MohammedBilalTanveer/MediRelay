"""Integration fixtures: real PostgreSQL test database (DECISIONS D-022).

If the database is unreachable, every integration test is SKIPPED with an explicit reason.
A skipped run must be reported as "not run", never as passed (TEST_PLAN §1).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config
from fastapi import Request
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, select, text, update
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import require_api_access, require_session_cookie
from app.core.actors import ActorContext
from app.core.config import REPO_ROOT
from app.core.permissions import ALL_PERMISSIONS
from app.db.session import Database
from app.models.identity import Role, User, UserRoleAssignment
from app.models.workflow import ProcurementProposal, TransferProposal

CREATOR_NAME = "Integration Test Administrator 1"
REVIEWER_NAME = "Integration Test Administrator 2"
CREATOR_LABEL = f"{CREATOR_NAME} - system_admin - simulated"
REVIEWER_LABEL = f"{REVIEWER_NAME} - system_admin - simulated"


class _TestDbSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")
    test_database_url: str | None = None


def _resolve_url() -> str | None:
    return _TestDbSettings().test_database_url


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "tests/integration" in item.nodeid.replace("\\", "/"):
            item.add_marker(pytest.mark.integration)


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = _resolve_url()
    if not url:
        pytest.skip("TEST_DATABASE_URL is not configured (.env or environment)")
    if not url.rstrip("/").endswith("_test"):
        pytest.fail("Refusing to run integration tests against a non-test database name")
    engine = create_engine(url, connect_args={"connect_timeout": 3})
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        pytest.skip(
            f"Test database unreachable ({type(exc).__name__}); start it with "
            "`docker compose up -d db`"
        )
    finally:
        engine.dispose()
    return url


@pytest.fixture
def database(test_database_url: str) -> Iterator[Database]:
    db = Database(test_database_url)
    yield db
    db.dispose()


BACKEND_DIR = Path(__file__).resolve().parents[2]


def alembic_config(url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logger"] = False
    return config


def attribute_seeded_proposals(database: Database, creator_user_id: uuid.UUID) -> None:
    with database.session() as session:
        session.execute(
            update(TransferProposal)
            .where(TransferProposal.created_by_user_id.is_(None))
            .values(created_by_user_id=creator_user_id)
        )
        session.execute(
            update(ProcurementProposal)
            .where(ProcurementProposal.created_by_user_id.is_(None))
            .values(created_by_user_id=creator_user_id)
        )
        session.commit()


def authenticated_test_client(client: TestClient) -> TestClient:
    """Give legacy API tests persisted admins and independent reviewer attribution."""
    database: Database = client.app.state.database
    with database.session() as session:
        role_id = session.scalar(select(Role.id).where(Role.code == "system_admin"))
        if role_id is None:
            raise AssertionError("The test seed must provide a system_admin role.")
        users = [
            User(
                id=uuid.uuid4(),
                email=f"integration-admin-{uuid.uuid4().hex}@example.com",
                display_name=(CREATOR_NAME, REVIEWER_NAME)[index],
                password_hash="not-used-by-dependency-override",
                status="active",
            )
            for index in range(2)
        ]
        session.add_all(users)
        session.flush()
        identities = [(user.id, user.display_name) for user in users]
        session.add_all(
            [
                UserRoleAssignment(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    role_id=role_id,
                    organization_id=None,
                    facility_id=None,
                    assigned_by=None,
                    assigned_at=datetime.now(UTC),
                )
                for user in users
            ]
        )
        session.commit()

    def make_context(user_id: uuid.UUID, display_name: str) -> SimpleNamespace:
        actor = ActorContext(
            user_id=user_id,
            display_name=display_name,
            role_code="system_admin",
            organization_ids=frozenset(),
            facility_ids=frozenset(),
        )
        return SimpleNamespace(
            user=SimpleNamespace(id=user_id),
            session=None,
            actor=actor,
            permissions=frozenset(ALL_PERMISSIONS),
            roles=frozenset({"system_admin"}),
            organization_ids=frozenset(),
            facility_ids=frozenset(),
        )

    creator_context, reviewer_context = [
        make_context(user_id, display_name) for user_id, display_name in identities
    ]
    client.app.state.integration_test_creator_user_id = identities[0][0]
    attribute_seeded_proposals(database, identities[0][0])

    def access_for_test_request(request: Request) -> SimpleNamespace:
        if request.url.path.endswith(("/approve", "/reject")):
            return reviewer_context
        return creator_context

    client.app.dependency_overrides[require_api_access] = access_for_test_request
    client.app.dependency_overrides[require_session_cookie] = lambda: None
    return client


@pytest.fixture
def migrated_database(database: Database, test_database_url: str) -> Database:
    """The test database upgraded to the latest Alembic revision."""
    command.upgrade(alembic_config(test_database_url), "head")
    return database
