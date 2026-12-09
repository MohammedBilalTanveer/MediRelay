"""Anomalies, backtest and resource equity (API_CONTRACT §3.9/§3.9a/§3.9b; DOMAIN_RULES §20-§22)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta

import pytest
from alembic import command
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
from app.seed.loader import load_seed
from app.seed.scenarios import DEMAND_ANOMALIES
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


def test_anomalies_find_every_seeded_spike_and_drop(client: TestClient) -> None:
    response = client.get("/api/v1/anomalies", params={"page_size": 100})
    assert response.status_code == 200
    body = response.json()
    assert body["meta"]["algorithm_version"] == "anomaly-mad-1.0.0"
    found = {
        (r["facility"]["code"], r["medicine"]["code"], r["date"], r["reason_codes"][0])
        for r in body["items"]
    }
    for facility, medicine, spike, drop in DEMAND_ANOMALIES:
        assert (facility, medicine, str(D - timedelta(days=spike)), "DEMAND_SPIKE") in found
        assert (facility, medicine, str(D - timedelta(days=drop)), "DEMAND_DROP") in found
    dates = [r["date"] for r in body["items"]]
    assert dates == sorted(dates, reverse=True)  # A5
    for row in body["items"]:
        assert abs(row["robust_z"]) >= 3.5
        assert row["window_days"] == 28
        if row["reason_codes"] == ["DEMAND_DROP"]:
            assert row["observed_quantity"] == 0 and row["deviation_pct"] == -100.0


def test_anomalies_filter_and_paging(client: TestClient) -> None:
    all_rows = client.get("/api/v1/anomalies", params={"page_size": 100}).json()["items"]
    target = all_rows[0]
    filtered = client.get(
        "/api/v1/anomalies",
        params={"facility_id": target["facility"]["id"], "medicine_id": target["medicine"]["id"]},
    ).json()
    assert filtered["total"] >= 1
    assert {r["facility"]["id"] for r in filtered["items"]} == {target["facility"]["id"]}
    page = client.get("/api/v1/anomalies", params={"page_size": 1, "page": 2}).json()
    assert len(page["items"]) == 1 and page["items"][0] == all_rows[1]


def test_seeded_anomalies_do_not_change_pinned_risk(client: TestClient) -> None:
    body = client.get("/api/v1/dashboard/summary").json()
    assert body["kpis"]["stockout_risk_counts"]["critical"] == 15


def test_backtest_report(client: TestClient) -> None:
    response = client.get("/api/v1/forecasts/backtest", params={"page_size": 100})
    assert response.status_code == 200
    body = response.json()
    assert body["meta"]["algorithm_version"] == "backtest-rolling-1.0.0"
    assert body["horizon_days"] == 7
    assert body["origins"][0] == str(D - timedelta(days=56))
    assert body["origins"][-1] == str(D - timedelta(days=7))
    assert [m["method"] for m in body["methods"]] == ["weighted_30_7", "adc_30_only", "adc_7_only"]
    for method in body["methods"]:
        assert method["evaluated_points"] > 0
        assert method["mae"] is not None and method["mae"] >= 0
        assert method["wape"] is not None and 0 <= method["wape"] < 100
    assert body["total"] + body["excluded_pairs"] == 271
    assert body["excluded_pairs"] >= 1  # the sparse-history pair (BT4)
    codes = {w["code"] for w in body["meta"]["warnings"]}
    assert "BACKTEST_INSUFFICIENT_HISTORY" in codes
    wapes = [p["wape"] for p in body["pairs"] if p["wape"] is not None]
    assert wapes == sorted(wapes, reverse=True)
    assert all(p["evaluated_points"] >= 7 for p in body["pairs"])


def test_equity_report(client: TestClient) -> None:
    response = client.get("/api/v1/network/equity")
    assert response.status_code == 200
    body = response.json()
    assert body["meta"]["algorithm_version"] == "equity-diagnostic-1.0.0"
    assert body["lookback_days"] == 30
    rows = body["facilities"]
    assert len(rows) == 15
    assert [r["facility"]["code"] for r in rows] == sorted(r["facility"]["code"] for r in rows)
    assert sum(r["critical_pairs"] for r in rows) == 15
    share = sum(r["share_of_network_critical_high_pct"] for r in rows)
    assert abs(share - 100) < 0.5
    for row in rows:
        assert row["priority_tier"] in (1, 2, 3)
        assert row["underserved"] == ("UNDERSERVED_FACILITY" in row["reason_codes"])


@pytest.mark.parametrize("lookback", [6, 91])
def test_equity_lookback_validation(client: TestClient, lookback: int) -> None:
    response = client.get("/api/v1/network/equity", params={"lookback_days": lookback})
    assert response.status_code == 422
