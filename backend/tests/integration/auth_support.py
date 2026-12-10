"""Shared account passphrase and fixtures for the authentication integration tests."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from alembic import command
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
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
