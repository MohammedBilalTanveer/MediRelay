"""Fixtures and request helpers for the M6 read-side tests (seeded database, business date
2026-12-07; scenarios S1-S10 are documented in app/seed/scenarios.py).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
from app.models import Facility, Medicine
from app.seed.loader import load_seed
from tests.integration.conftest import alembic_config, authenticated_test_client

D = date(2026, 12, 7)
Json = dict[str, Any]


@pytest.fixture(scope="module")
def seeded(test_database_url: str) -> Iterator[Database]:
    command.upgrade(alembic_config(test_database_url), "head")
    db = Database(test_database_url)
    with db.session() as session:
        load_seed(session, D)
    yield db
    db.dispose()


@pytest.fixture
def client(seeded: Database, test_database_url: str) -> TestClient:
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None,
        app_env="test",
        app_mode="demo",
        app_business_date=D,
        database_url=test_database_url,
        cors_origins=["http://localhost:5173"],
    )
    return authenticated_test_client(
        TestClient(create_app(settings, database=seeded), raise_server_exceptions=False)
    )


@pytest.fixture(scope="module")
def fid(seeded: Database) -> dict[str, uuid.UUID]:
    with seeded.session() as session:
        return {f.code: f.id for f in session.scalars(select(Facility))}


@pytest.fixture(scope="module")
def mid(seeded: Database) -> dict[str, uuid.UUID]:
    with seeded.session() as session:
        return {m.code: m.id for m in session.scalars(select(Medicine))}


def options(
    client: TestClient,
    fid: dict[str, uuid.UUID],
    mid: dict[str, uuid.UUID],
    facility: str,
    medicine: str,
    horizon: int | None = None,
) -> Json:
    url = (
        f"/api/v1/redistribution/options?recipient_facility_id={fid[facility]}"
        f"&medicine_id={mid[medicine]}"
    )
    if horizon is not None:
        url += f"&horizon_days={horizon}"
    response = client.get(url)
    assert response.status_code == 200, response.text
    body: Json = response.json()
    return body


def by_donor(body: Json) -> dict[str, Json]:
    return {c["donor"]["code"]: c for c in body["candidates"]}


def recommendation(
    client: TestClient,
    fid: dict[str, uuid.UUID],
    mid: dict[str, uuid.UUID],
    facility: str,
    medicine: str,
) -> Json:
    response = client.get(
        f"/api/v1/procurement/recommendations?facility_id={fid[facility]}&medicine_id={mid[medicine]}"
    )
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    row: Json = items[0]
    return row
