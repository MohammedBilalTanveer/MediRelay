"""M1: PostgreSQL reachable, Alembic baseline applies and reverts, /health uses the real DB."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _alembic_config(url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logger"] = False
    return config


def test_database_ping(database: Database) -> None:
    assert database.ping() is True


def test_alembic_baseline_upgrade_and_downgrade(database: Database, test_database_url: str) -> None:
    config = _alembic_config(test_database_url)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    with database.engine.connect() as connection:
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert version == "0001_baseline"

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
