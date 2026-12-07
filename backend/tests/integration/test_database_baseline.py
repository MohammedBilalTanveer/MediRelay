"""PostgreSQL reachable, every Alembic revision applies and reverts, /health uses the real DB."""

from __future__ import annotations

from collections.abc import Callable

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
from tests.integration.conftest import alembic_config

HEAD_REVISION = "0002_domain_schema"


def test_database_ping(database: Database) -> None:
    assert database.ping() is True


def test_alembic_upgrade_and_downgrade(database: Database, test_database_url: str) -> None:
    config = alembic_config(test_database_url)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    with database.engine.connect() as connection:
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert version == HEAD_REVISION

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
