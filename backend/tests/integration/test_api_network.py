"""M8: network overview for the Digital Twin (API_CONTRACT §3.13), read-only, no login."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date
from decimal import Decimal

import pytest
from alembic import command
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
from app.seed.loader import load_seed
from app.services.network import schematic_layout
from tests.integration.conftest import alembic_config, authenticated_test_client

D = date(2026, 12, 7)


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


def test_network_overview_shape_and_counts(client: TestClient) -> None:
    response = client.get("/api/v1/network/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["coordinate_system"] == "schematic_normalised"
    assert body["location_is_synthetic"] is True
    nodes = body["nodes"]
    assert len(nodes) == 15
    for node in nodes:
        assert 0 <= node["layout"]["x"] <= 1 and 0 <= node["layout"]["y"] <= 1
        assert node["surplus_medicine_count"] >= 0
    # Same engine as the dashboard: network-wide critical count is the pinned 11.
    assert sum(n["risk_counts"]["critical"] for n in nodes) == 15
    assert sum(sum(n["risk_counts"].values()) for n in nodes) == 271
    assert len(body["edges"]) == 72
    assert all(e["is_synthetic"] for e in body["edges"])
    unavailable = [e for e in body["edges"] if e["status"] == "unavailable"]
    assert len(unavailable) >= 1
    ids = {n["facility"]["id"] for n in nodes}
    for t in body["transfers"]:
        assert t["status"] in {"proposed", "approved", "dispatched_simulated"}
        assert t["donor_facility_id"] in ids and t["recipient_facility_id"] in ids
    assert any("schematic" in line for line in body["meta"]["limitations"])


def test_schematic_layout_is_normalised_and_north_up() -> None:
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    layout = schematic_layout(
        {
            a: (Decimal("10"), Decimal("20")),  # south-west
            b: (Decimal("12"), Decimal("24")),  # north-east
            c: (Decimal("11"), Decimal("22")),
        }
    )
    assert layout[a].x < layout[c].x < layout[b].x
    assert layout[b].y < layout[c].y < layout[a].y  # north is up
    assert min(p.x for p in layout.values()) == pytest.approx(0.08)
    assert max(p.y for p in layout.values()) == pytest.approx(0.92)
    single = schematic_layout({a: (Decimal("5"), Decimal("5"))})
    assert single[a].x == pytest.approx(0.08)
    assert schematic_layout({}) == {}
