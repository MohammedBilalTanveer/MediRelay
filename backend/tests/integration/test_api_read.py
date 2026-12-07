"""M3/M4: public read APIs (no login, D-044) against the seeded PostgreSQL test database."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
from app.models import Facility, InventoryBatch
from app.seed.loader import load_seed
from tests.integration.conftest import alembic_config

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
    return TestClient(create_app(settings, database=seeded), raise_server_exceptions=False)


@pytest.fixture
def ids(seeded: Database) -> dict[str, uuid.UUID]:
    with seeded.session() as session:
        return {f.code: f.id for f in session.scalars(select(Facility))}


# --- facilities -----------------------------------------------------------------------------


def test_facility_list_with_risk_counts(client: TestClient) -> None:
    response = client.get("/api/v1/facilities?page_size=100")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == len(body["items"]) >= 2
    first = body["items"][0]
    assert first["location_is_synthetic"] is True
    total_pairs = sum(sum(f["risk_counts"].values()) for f in body["items"] if f["risk_counts"])
    assert total_pairs == 132  # pinned in test_seed_scenarios
    criticals = sum(f["risk_counts"]["critical"] for f in body["items"] if f["risk_counts"])
    assert criticals == 11


def test_facility_list_pagination_and_validation(client: TestClient) -> None:
    page = client.get("/api/v1/facilities?page=2&page_size=2").json()
    assert page["page"] == 2 and page["page_size"] == 2 and len(page["items"]) <= 2
    bad = client.get("/api/v1/facilities?page_size=101")
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_facility_is_404(client: TestClient) -> None:
    response = client.get(f"/api/v1/facilities/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_inventory_summary_is_per_medicine(client: TestClient, ids: dict[str, uuid.UUID]) -> None:
    response = client.get(f"/api/v1/facilities/{ids['NV-CHC04']}/inventory-summary")
    assert response.status_code == 200
    body = response.json()
    assert body["meta"]["as_of"] == "2026-12-07"
    assert body["meta"]["algorithm_version"] == "forecast-baseline-1.0.0"
    assert body["meta"]["limitations"]
    codes = [item["medicine"]["code"] for item in body["items"]]
    assert codes == sorted(codes) and len(codes) == len(set(codes))
    for item in body["items"]:
        assert item["usable_available_quantity"] == (
            item["usable_quantity"] - item["reserved_quantity"]
        )
        assert item["on_hand_total"] == (
            item["usable_quantity"] + item["blocked_quantity"] + item["expired_quantity"]
        )


# --- medicines and inventory ----------------------------------------------------------------


def test_medicines_list_and_detail(client: TestClient) -> None:
    body = client.get("/api/v1/medicines?page_size=100").json()
    assert body["total"] == len(body["items"]) > 0
    one = client.get(f"/api/v1/medicines/{body['items'][0]['id']}")
    assert one.status_code == 200
    assert client.get(f"/api/v1/medicines/{uuid.uuid4()}").status_code == 404


def test_inventory_list_filters_and_sort(client: TestClient, ids: dict[str, uuid.UUID]) -> None:
    body = client.get(
        f"/api/v1/inventory?facility_id={ids['NV-DH02']}&sort=-expires_on&page_size=100",
    ).json()
    assert body["items"] and all(r["facility"]["code"] == "NV-DH02" for r in body["items"])
    dates = [r["expires_on"] for r in body["items"]]
    assert dates == sorted(dates, reverse=True)
    for row in body["items"]:
        assert row["is_expired"] == (row["expires_on"] <= "2026-12-07")
        assert row["available_quantity"] == max(
            row["on_hand_quantity"] - row["reserved_quantity"], 0
        )

    expiring = client.get("/api/v1/inventory?expiring_within_days=30").json()
    assert all(r["days_to_expiry"] <= 30 for r in expiring["items"])
    wildcard = client.get("/api/v1/inventory?search=%25").json()
    assert wildcard["total"] == 0  # LIKE wildcards are escaped
    assert client.get("/api/v1/inventory?sort=bogus").status_code == 422


def test_batch_detail(client: TestClient, seeded: Database) -> None:
    with seeded.session() as session:
        batches = {
            code: batch_id
            for batch_id, code in session.execute(
                select(InventoryBatch.id, Facility.code).join(
                    Facility, Facility.id == InventoryBatch.facility_id
                )
            )
        }
    detail = client.get(f"/api/v1/inventory/batches/{batches['NV-DH02']}")
    assert detail.status_code == 200
    body = detail.json()
    assert isinstance(body["reservations"], list)
    assert len(body["movements"]) <= 50
    missing = client.get(f"/api/v1/inventory/batches/{uuid.uuid4()}")
    assert missing.status_code == 404


# --- no-login boundary ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/facilities",
        "/api/v1/medicines",
        "/api/v1/inventory",
        "/api/v1/forecasts/stockout",
        "/api/v1/expiry/risks",
        "/api/v1/dashboard/summary",
    ],
)
def test_read_endpoints_need_no_credentials(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 200


def test_auth_endpoints_do_not_exist(client: TestClient) -> None:
    assert client.post("/api/v1/auth/login", json={}).status_code == 404
    assert client.get("/api/v1/auth/me").status_code == 404


# --- forecasts (M4) -------------------------------------------------------------------------


def test_stockout_list_is_s6_ordered_and_pinned(client: TestClient) -> None:
    body = client.get("/api/v1/forecasts/stockout?page_size=100").json()
    assert body["total"] == 132
    assert body["meta"]["algorithm_version"] == "forecast-baseline-1.0.0"
    rows = body["items"]
    assert [r["risk_level"] for r in rows[:11]] == ["critical"] * 11
    first = rows[0]
    assert (first["facility"]["code"], first["medicine"]["code"]) == ("NV-CHC04", "INS-HUM-100")
    assert first["days_until_stockout"] == 0
    critical = client.get("/api/v1/forecasts/stockout?risk_level=critical").json()
    assert critical["total"] == 11
    assert client.get("/api/v1/forecasts/stockout?horizon_days=3").status_code == 422


def test_stockout_detail_matches_engine(client: TestClient, ids: dict[str, uuid.UUID]) -> None:
    rows = client.get(
        f"/api/v1/forecasts/stockout?facility_id={ids['NV-CHC04']}&page_size=100"
    ).json()["items"]
    amx = next(r for r in rows if r["medicine"]["code"] == "AMX-500-CAP")
    detail = client.get(
        f"/api/v1/forecasts/stockout/{ids['NV-CHC04']}/{amx['medicine']['id']}"
    ).json()
    assert detail["risk_level"] == "critical"
    assert detail["days_until_stockout"] == 2
    assert len(detail["history"]) == 90
    assert detail["history"][-1]["date"] == "2026-12-06"
    assert detail["projection"] and detail["projection"][0]["date"] == "2026-12-07"
    assert "STOCKOUT_WITHIN_CRITICAL_WINDOW" in detail["meta"]["reason_codes"]
    assert "run out on" in detail["explanation"]
    q = detail["quantities"]
    assert q["usable_available_quantity"] == q["usable_quantity"] - q["reserved_quantity"]
    missing = client.get(f"/api/v1/forecasts/stockout/{ids['NV-CHC04']}/{uuid.uuid4()}")
    assert missing.status_code == 404


# --- expiry + dashboard (M5) ----------------------------------------------------------------


def test_expiry_risks_ordered_and_filtered(client: TestClient) -> None:
    body = client.get("/api/v1/expiry/risks?page_size=100").json()
    assert body["meta"]["algorithm_version"] == "fefo-projection-1.0.0"
    assert body["total"] > 0
    order = {"high": 0, "medium": 1, "low": 3}
    ranks = [order[r["risk_level"]] for r in body["items"] if r["risk_level"]]
    assert ranks == sorted(ranks)
    high = client.get("/api/v1/expiry/risks?risk_level=high&page_size=100").json()
    assert all(r["risk_level"] == "high" for r in high["items"])
    for r in high["items"]:
        assert r["projected_residual_at_expiry"] > 0
        assert r["available_quantity"] == r["on_hand_quantity"] - r["reserved_quantity"]
    narrow_response = client.get("/api/v1/expiry/risks?window_days=7")
    assert narrow_response.status_code == 200, narrow_response.text
    narrow = narrow_response.json()
    assert narrow["total"] <= body["total"]
    assert client.get("/api/v1/expiry/risks?window_days=5").status_code == 422


def test_dashboard_summary_counts_without_summing_units(client: TestClient) -> None:
    body = client.get("/api/v1/dashboard/summary").json()
    kpis = body["kpis"]
    assert kpis["stockout_risk_counts"]["critical"] == 11
    assert sum(kpis["stockout_risk_counts"].values()) == 132
    assert kpis["facilities_monitored"] == len(body["facility_health"])
    assert sum(h["risk_counts"]["critical"] for h in body["facility_health"]) == 11
    critical = body["critical_items"]
    assert len(critical) == 10
    assert (critical[0]["facility"]["code"], critical[0]["medicine"]["code"]) == (
        "NV-CHC04",
        "INS-HUM-100",
    )
    assert len(body["upcoming_expiry"]) <= 10
    assert 0 < len(body["recent_activity"]) <= 5
    assert all(a["actor_label"] for a in body["recent_activity"])


def test_dashboard_facility_scope(client: TestClient, ids: dict[str, uuid.UUID]) -> None:
    body = client.get(f"/api/v1/dashboard/summary?facility_id={ids['NV-CHC04']}").json()
    assert body["kpis"]["facilities_monitored"] == 1
    assert all(r["facility"]["code"] == "NV-CHC04" for r in body["critical_items"])
    assert client.get(f"/api/v1/dashboard/summary?facility_id={uuid.uuid4()}").status_code == 404
