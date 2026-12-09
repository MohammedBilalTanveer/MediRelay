"""Dashboard window KPIs (API_CONTRACT §3.3 D-058 additive block)."""

# ruff: noqa: F811, F401

from __future__ import annotations

import uuid
from datetime import datetime, time, timedelta, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

import app.algorithms.procurement as procurement_algorithm
import app.services.dashboard as dashboard_service
from app.db.session import Database
from tests.integration.workflow_support import D, client, fid, seeded

URL = "/api/v1/dashboard/summary"
UTC = timezone.utc  # noqa: UP017


def _kpis(client: TestClient, **params: object) -> dict[str, Any]:
    response = client.get(URL, params=params)
    assert response.status_code == 200, response.text
    kpis: dict[str, Any] = response.json()["kpis"]
    return kpis


def _set_reviewed(db: Database, code: str, days_before: int, status: str) -> None:
    """Review timestamp at noon, `days_before` days before D (negative = after D)."""
    stamp = datetime.combine(D - timedelta(days=days_before), time(12, 0), tzinfo=UTC)
    with db.session() as session:
        session.execute(
            text(
                "UPDATE transfer_proposals SET reviewed_at = :t, status = :s "
                "WHERE proposal_code = :c"
            ),
            {"t": stamp, "s": status, "c": code},
        )
        session.commit()


def _age_all(db: Database) -> None:
    with db.session() as session:
        session.execute(
            text("UPDATE transfer_proposals SET reviewed_at = :t WHERE reviewed_at IS NOT NULL"),
            {"t": datetime.combine(D - timedelta(days=400), time(12, 0), tzinfo=UTC)},
        )
        session.commit()


def test_window_default_echo_and_validation(client: TestClient) -> None:
    assert _kpis(client)["window_days"] == 30
    for w in (7, 30, 90):
        assert _kpis(client, window_days=w)["window_days"] == w
    for bad in (1, 14, 0, "x"):
        r = client.get(URL, params={"window_days": bad})
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_existing_kpis_unchanged_by_window(client: TestClient) -> None:
    a, b = _kpis(client, window_days=7), _kpis(client, window_days=90)
    for key in (
        "facilities_monitored",
        "medicines_tracked",
        "stockout_risk_counts",
        "expiry_at_risk_batches",
        "pending_transfer_approvals",
        "pending_procurement_approvals",
        "transfers_in_transit",
        "procurement_actions",
    ):
        assert a[key] == b[key]


def test_dashboard_loads_pair_inputs_once(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = dashboard_service.load_pair_inputs
    calls = 0

    def counted_load(*args: object, **kwargs: object) -> object:
        nonlocal calls
        calls += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(dashboard_service, "load_pair_inputs", counted_load)
    response = client.get(URL)
    assert response.status_code == 200, response.text
    assert calls == 1


def test_dashboard_reuses_forecasts_for_procurement(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_reforecast(**_: object) -> None:
        raise AssertionError("dashboard procurement should reuse the computed forecast")

    monkeypatch.setattr(procurement_algorithm, "forecast_stockout", unexpected_reforecast)
    response = client.get(URL)
    assert response.status_code == 200, response.text


def test_procurement_actions_match_recommendations(
    client: TestClient,
    fid: dict[str, uuid.UUID],
) -> None:
    def expected(**params: object) -> int:
        r = client.get(
            "/api/v1/procurement/recommendations",
            params={"recommendation_status": "order_recommended", "page_size": 100, **params},
        )
        assert r.status_code == 200, r.text
        return int(r.json()["total"])

    assert _kpis(client)["procurement_actions"] == expected() > 0
    facility = str(fid["NV-CHC04"])
    assert _kpis(client, facility_id=facility)["procurement_actions"] == expected(
        facility_id=facility
    )


def test_anomalies_in_window(
    client: TestClient,
    fid: dict[str, uuid.UUID],
) -> None:
    rows = client.get("/api/v1/anomalies", params={"page_size": 100}).json()["items"]
    assert rows

    def count(window: int, facility: str | None = None) -> int:
        start = str(D - timedelta(days=window - 1))
        return sum(
            1
            for r in rows
            if r["date"] >= start and (facility is None or r["facility"]["id"] == facility)
        )

    for w in (7, 30, 90):
        assert _kpis(client, window_days=w)["demand_anomalies_in_window"] == count(w)
    target = rows[0]["facility"]["id"]
    scoped = _kpis(client, window_days=30, facility_id=target)
    assert scoped["demand_anomalies_in_window"] == count(30, target)
    assert count(7) <= count(30) == count(90)


def test_approved_transfers_window_and_after_business_date(
    client: TestClient,
    seeded: Database,
) -> None:
    _age_all(seeded)
    assert _kpis(client, window_days=7)["approved_transfers_in_window"] == 0
    _set_reviewed(seeded, "TRF-2026-0001", 3, "approved")
    _set_reviewed(seeded, "TRF-2026-0002", 20, "received_simulated")
    _set_reviewed(seeded, "TRF-2026-0003", 60, "dispatched_simulated")
    assert _kpis(client, window_days=7)["approved_transfers_in_window"] == 1
    assert _kpis(client, window_days=30)["approved_transfers_in_window"] == 2
    assert _kpis(client, window_days=90)["approved_transfers_in_window"] == 3
    # Reviewed AFTER the business date (demo action): still counted (no upper bound).
    _set_reviewed(seeded, "TRF-2026-0004", -5, "approved")
    assert _kpis(client, window_days=7)["approved_transfers_in_window"] == 2
    # Rejected transfers never count.
    _set_reviewed(seeded, "TRF-2026-0005", 1, "rejected")
    assert _kpis(client, window_days=7)["approved_transfers_in_window"] == 2
    # Boundary: D-6 (window start for 7 days) is included, D-7 is not.
    _set_reviewed(seeded, "TRF-2026-0001", 6, "approved")
    _set_reviewed(seeded, "TRF-2026-0002", 7, "approved")
    assert _kpis(client, window_days=7)["approved_transfers_in_window"] == 2


def test_scope_applies_to_every_new_kpi(
    client: TestClient,
    seeded: Database,
    fid: dict[str, uuid.UUID],
) -> None:
    _age_all(seeded)
    # TRF-0001: NV-CMS07 -> NV-DH03 ; TRF-0003: NV-DH02 -> NV-CHC04 (donor or recipient counts)
    _set_reviewed(seeded, "TRF-2026-0001", 2, "approved")
    _set_reviewed(seeded, "TRF-2026-0003", 2, "approved")
    assert _kpis(client)["approved_transfers_in_window"] == 2
    for code in ("NV-CMS07", "NV-DH03", "NV-CHC04", "NV-DH02"):
        got = _kpis(client, facility_id=str(fid[code]))["approved_transfers_in_window"]
        assert got == 1, code
    with seeded.session() as session:
        session.execute(text("UPDATE facilities SET region = 'Elsewhere' WHERE code = 'NV-DH03'"))
        session.commit()
    assert _kpis(client, region="Elsewhere")["approved_transfers_in_window"] == 1
    nothing = _kpis(client, region="Nowhere")
    assert nothing["approved_transfers_in_window"] == 0
    assert nothing["procurement_actions"] == 0
    assert nothing["demand_anomalies_in_window"] == 0
