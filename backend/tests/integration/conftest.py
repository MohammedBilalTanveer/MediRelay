"""Integration fixtures: real PostgreSQL test database (DECISIONS D-022).

If the database is unreachable, every integration test is SKIPPED with an explicit reason.
A skipped run must be reported as "not run", never as passed (TEST_PLAN §1).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import REPO_ROOT
from app.db.session import Database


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
