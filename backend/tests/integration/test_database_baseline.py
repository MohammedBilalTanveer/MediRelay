"""PostgreSQL reachable, every Alembic revision applies and reverts, /health uses the real DB."""

from __future__ import annotations

from collections.abc import Callable

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
from app.models.reference import Facility
from app.models.workflow import ProcurementProposal, ScenarioRun, TransferProposal
from tests.integration.conftest import alembic_config

HEAD_REVISION = "0005_access_control_hardening"


def test_database_ping(database: Database) -> None:
    assert database.ping() is True


def test_alembic_upgrade_and_downgrade(database: Database, test_database_url: str) -> None:
    config = alembic_config(test_database_url)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    with database.engine.connect() as connection:
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert version == HEAD_REVISION
    with database.engine.connect() as connection:
        inspector = inspect(connection)
        for table in (
            "organizations",
            "users",
            "roles",
            "permissions",
            "role_permissions",
            "user_facility_memberships",
            "user_role_assignments",
            "sessions",
        ):
            assert inspector.has_table(table), table

    command.downgrade(config, "base")
    with database.engine.connect() as connection:
        assert inspect(connection).has_table("alembic_version")
        rows = connection.execute(text("SELECT count(*) FROM alembic_version")).scalar_one()
    assert rows == 0
    command.upgrade(config, "head")


def test_health_endpoint_against_real_database(
    database: Database, make_settings: Callable[..., Settings]
) -> None:
    client = TestClient(create_app(make_settings(), database=database))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_identity_columns_match_orm_mappings(database: Database) -> None:
    with database.session() as session:
        session.execute(select(Facility.organization_id).limit(0))
        session.execute(select(TransferProposal.created_by_user_id).limit(0))
        session.execute(select(TransferProposal.reviewed_by_user_id).limit(0))
        session.execute(select(ProcurementProposal.created_by_user_id).limit(0))
        session.execute(select(ProcurementProposal.reviewed_by_user_id).limit(0))
        session.execute(select(ScenarioRun.created_by_user_id).limit(0))
