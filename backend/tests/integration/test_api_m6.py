"""M6: redistribution options, recipient options and procurement recommendations (read side).

Runs against the seeded PostgreSQL test database at the pinned business date 2026-12-07. Scenario
numbers (S1-S10) are documented in app/seed/scenarios.py; values pinned here were observed from
the real endpoints and cross-checked by hand against that document.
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


# --- redistribution options: pinned seeded outcomes -------------------------------------------


def test_critical_pair_options_s1(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    """NV-CHC04 x AMX-500-CAP: 150 usable, ADC 60 -> stockout D+2, 30-day gap 1650."""
    body = options(client, fid, mid, "NV-CHC04", "AMX-500-CAP")
    meta = body["meta"]
    assert meta["as_of"] == "2026-12-07"
    assert meta["algorithm_version"] == "redistribution-1.0.0"
    assert meta["policy"]["receiving_buffer_days"] == 7
    assert meta["assumptions"] and meta["limitations"]
    recipient = body["recipient"]
    assert recipient["facility"]["code"] == "NV-CHC04"
    assert recipient["medicine"]["code"] == "AMX-500-CAP"
    assert recipient["usable_available_quantity"] == 150
    assert recipient["adjusted_adc"] == 60.0
    assert recipient["projected_stockout_date"] == "2026-12-09"
    assert recipient["recipient_gap"] == 1650
    assert recipient["horizon_days"] == 30

    order = [c["donor"]["code"] for c in body["candidates"]]
    # R7: preventive feasible first (qty desc, arrival asc, donor code), then the late ones,
    # then rejected.
    assert order[:6] == [
        "NV-CMS07",
        "NV-DH02",
        "NV-RH01",
        "NV-CHC05",
        "NV-DH03",
        "NV-PHC06",
    ]
    donors = by_donor(body)
    # Other regions have no direct route to NV-CHC04 (D-060): listed last, always rejected.
    assert all(code[:3] in ("SM-", "TW-") for code in order[6:])
    assert all(donors[code]["status"] == "rejected" for code in order[6:])
    dh02 = donors["NV-DH02"]
    assert dh02["status"] == "feasible" and dh02["is_preventive"] is True
    assert dh02["transfer_quantity"] == 1650
    assert dh02["estimated_arrival_date"] == "2026-12-09"  # D + 1 handling + 1 transit
    assert dh02["donor_usable_available_before"] == 4000
    assert dh02["donor_protected_quantity"] == 1890  # 90 x (14 lead + 7 buffer)
    assert dh02["donor_surplus"] == 2110
    assert dh02["donor_usable_available_after"] == 2350 >= dh02["donor_protected_quantity"]
    assert [b["quantity"] for b in dh02["batches"]] == [1500, 150]  # FEFO: earliest expiry first
    assert sum(b["quantity"] for b in dh02["batches"]) == dh02["transfer_quantity"]
    assert dh02["route_id"] is not None and dh02["estimated_transport_days"] == 1

    late = donors["NV-CHC05"]
    assert late["status"] == "feasible" and late["is_preventive"] is False
    assert late["transfer_quantity"] == 1620  # nothing can arrive before the D+2 stockout day
    assert [w["code"] for w in late["warnings"]] == ["TRANSPORT_EXCEEDS_SHORTAGE_WINDOW"]

    closed = donors["NV-PHC06"]
    assert closed["status"] == "rejected"
    assert closed["reason_codes"] == ["DONOR_CLOSED_OR_INACTIVE"]
    assert closed["transfer_quantity"] == 0 and closed["is_preventive"] is False


def test_protected_stock_and_closed_donors_s2(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    body = options(client, fid, mid, "NV-CHC05", "PCM-500-TAB")
    assert body["recipient"]["recipient_gap"] == 2700
    assert body["recipient"]["projected_stockout_date"] == "2026-12-10"
    donors = by_donor(body)
    dh03 = donors["NV-DH03"]
    assert dh03["transfer_quantity"] == 530  # surplus: 2000 - protected 1470
    assert dh03["donor_surplus"] == 530 and dh03["donor_usable_available_after"] == 1470
    assert dh03["reason_codes"] == ["PARTIAL_COVERAGE"]
    rh01 = donors["NV-RH01"]
    assert rh01["reason_codes"] == ["DONOR_PROTECTED_STOCK_BREACH"]  # 3000 usable < protected 3150
    assert rh01["donor_protected_quantity"] == 3150 and rh01["donor_surplus"] == 0
    assert donors["NV-DH02"]["reason_codes"] == ["TRANSPORT_ROUTE_UNAVAILABLE"]
    assert donors["NV-PHC06"]["reason_codes"] == ["DONOR_CLOSED_OR_INACTIVE"]
    # The overdue confirmed shipment (SHP-2026-0003) is not counted as supply.
    assert "INBOUND_OVERDUE" in [w["code"] for w in body["meta"]["warnings"]]


def test_reserved_donor_stock_is_respected_s6(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    body = options(client, fid, mid, "NV-DH03", "INS-HUM-100")
    donors = by_donor(body)
    cms07 = donors["NV-CMS07"]  # its only batch is fully reserved by approved TRF-2026-0004
    assert cms07["status"] == "rejected"
    assert "STOCK_ALREADY_RESERVED" in cms07["reason_codes"]
    assert cms07["donor_usable_available_before"] == 0
    assert donors["NV-RH01"]["reason_codes"] == ["DONOR_PROTECTED_STOCK_BREACH"]  # 204 > 200
    assert donors["NV-PHC06"]["reason_codes"] == ["DONOR_CLOSED_OR_INACTIVE"]
    assert all(c["status"] == "rejected" for c in body["candidates"])


def test_cold_chain_and_expiry_rescue_s3(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    body = options(client, fid, mid, "NV-DH02", "OXY-10-INJ")
    assert body["recipient"]["projected_stockout_date"] == "2026-12-13"
    rh01 = by_donor(body)["NV-RH01"]
    assert rh01["status"] == "feasible" and rh01["transfer_quantity"] == 240
    first = rh01["batches"][0]
    # Batch A expires D+28: the recipient can consume D+2..D+20 (19 days x 10) before the buffer.
    assert (first["available_quantity"], first["absorbable_units"], first["quantity"]) == (
        400,
        190,
        190,
    )
    assert rh01["units_rescued_from_expiry"] == 190
    # Cold-chain medicine to a facility without cold storage is unsupported everywhere.
    no_cold = options(client, fid, mid, "NV-CHC05", "OXY-10-INJ")
    assert no_cold["recipient"]["usable_available_quantity"] == 0
    assert all(
        "STORAGE_REQUIREMENT_UNSUPPORTED" in c["reason_codes"] for c in no_cold["candidates"]
    )
    assert all(c["status"] == "rejected" for c in no_cold["candidates"])


def test_batch_expiring_before_arrival_s4(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    body = options(client, fid, mid, "NV-DH02", "MET-500-TAB")
    # Confirmed 1000 inbound at D+4 is counted, so the stockout moves to D+26 (2027-01-02).
    assert body["recipient"]["projected_stockout_date"] == "2027-01-02"
    assert body["recipient"]["recipient_gap"] == 200
    dh03 = by_donor(body)["NV-DH03"]
    assert dh03["status"] == "rejected"
    assert dh03["reason_codes"] == ["BATCH_EXPIRES_BEFORE_ARRIVAL"]


def test_insufficient_and_zero_demand_have_no_candidates_s9(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    sparse = options(client, fid, mid, "NV-CHC05", "ZNC-20-DTB")  # 3 observed days in 30
    assert sparse["candidates"] == []
    assert sparse["recipient"]["adjusted_adc"] is None
    assert sparse["recipient"]["projected_stockout_date"] is None
    assert sparse["recipient"]["recipient_gap"] == 0
    assert sparse["recipient"]["usable_available_quantity"] == 150
    assert "DATA_INSUFFICIENT" in sparse["meta"]["reason_codes"]
    assert "INSUFFICIENT_DEMAND_HISTORY" in sparse["meta"]["reason_codes"]
    assert any("insufficient" in text for text in sparse["meta"]["limitations"])

    zero = options(client, fid, mid, "NV-CHC04", "ENA-5-TAB")  # 90 observed zero days
    assert zero["candidates"] == []
    assert zero["recipient"]["adjusted_adc"] == 0.0
    assert zero["recipient"]["projected_stockout_date"] is None
    assert zero["recipient"]["recipient_gap"] == 0
    assert "NO_RECIPIENT_GAP" in zero["meta"]["reason_codes"]


def test_imputed_days_surface_as_limited_not_confident_s9(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    body = options(client, fid, mid, "NV-RH01", "AML-5-TAB")
    assert "IMPUTED_DAYS_EXCLUDED" in [w["code"] for w in body["meta"]["warnings"]]


def test_unusable_batches_are_never_transfer_candidates(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    banned: set[str] = set()
    for status in ("recalled", "quarantined", "damaged", "blocked"):
        items = client.get(f"/api/v1/inventory?status={status}&page_size=100").json()["items"]
        banned.update(b["id"] for b in items)
    expired = client.get("/api/v1/inventory?page_size=100&search=ORS").json()["items"]
    banned.update(b["id"] for b in expired if b["is_expired"])
    assert len(banned) >= 3  # recalled SAL, quarantined RL, expired ORS in the seed

    checked = 0
    for level in ("critical", "high", "medium"):
        rows = client.get(f"/api/v1/forecasts/stockout?risk_level={level}&page_size=100").json()[
            "items"
        ]
        for row in rows:
            body = options(client, fid, mid, row["facility"]["code"], row["medicine"]["code"])
            for candidate in body["candidates"]:
                checked += 1
                used = {b["batch_id"] for b in candidate["batches"] if b["quantity"] > 0}
                assert not banned & used
                if candidate["status"] == "rejected":
                    assert not used
    assert checked > 50


def test_every_candidate_respects_the_invariants(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    rows = client.get("/api/v1/forecasts/stockout?risk_level=critical&page_size=100").json()[
        "items"
    ]
    assert rows
    feasible_seen = 0
    for row in rows:
        body = options(client, fid, mid, row["facility"]["code"], row["medicine"]["code"])
        gap = body["recipient"]["recipient_gap"]
        candidates = body["candidates"]
        statuses = [c["status"] for c in candidates]
        assert statuses == sorted(statuses, key=lambda s: s != "feasible")  # rejected last
        feasible = [c for c in candidates if c["status"] == "feasible"]
        for c in feasible:
            feasible_seen += 1
            quantity = c["transfer_quantity"]
            assert 0 < quantity <= min(gap, c["donor_surplus"])
            assert quantity == sum(b["quantity"] for b in c["batches"])
            assert all(
                b["quantity"] <= min(b["available_quantity"], b["absorbable_units"])
                for b in c["batches"]
            )
            assert (
                c["donor_usable_available_after"] == c["donor_usable_available_before"] - quantity
            )
            assert c["donor_usable_available_after"] >= c["donor_protected_quantity"]
            assert c["units_rescued_from_expiry"] >= 0
        keys = [
            (
                not c["is_preventive"],
                -c["transfer_quantity"],
                c["estimated_arrival_date"],
                -c["units_rescued_from_expiry"],
                c["donor"]["code"],
            )
            for c in feasible
        ]
        assert keys == sorted(keys)
        rejected = [c for c in candidates if c["status"] == "rejected"]
        assert all(c["reason_codes"] and c["transfer_quantity"] == 0 for c in rejected)
        assert [c["donor"]["code"] for c in rejected] == sorted(
            c["donor"]["code"] for c in rejected
        )
    assert feasible_seen > 10


def test_options_validation_and_not_found(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    base = f"/api/v1/redistribution/options?recipient_facility_id={fid['NV-CHC04']}"
    missing = client.get(base)
    assert missing.status_code == 422 and missing.json()["error"]["code"] == "VALIDATION_ERROR"
    for horizon in (6, 91):
        bad = client.get(f"{base}&medicine_id={mid['AMX-500-CAP']}&horizon_days={horizon}")
        assert bad.status_code == 422
    unknown = client.get(f"{base}&medicine_id={uuid.uuid4()}")
    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "NOT_FOUND"
    short = options(client, fid, mid, "NV-CHC04", "AMX-500-CAP", horizon=7)
    assert short["recipient"]["horizon_days"] == 7
    assert (
        short["recipient"]["recipient_gap"] == 270
    )  # 7 x 60 demand - 150 usable + 0 inbound ... = 270


# --- recipient options (R8) -------------------------------------------------------------------


def test_recipient_options_for_one_batch_s3(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    batches = client.get(
        f"/api/v1/inventory?facility_id={fid['NV-RH01']}&medicine_id={mid['OXY-10-INJ']}"
    ).json()["items"]
    near_expiry = batches[0]  # sorted by expiry: batch A, 400 units expiring D+28
    assert near_expiry["days_to_expiry"] == 28
    response = client.get(f"/api/v1/redistribution/recipient-options?batch_id={near_expiry['id']}")
    assert response.status_code == 200
    body = response.json()
    assert body["batch"]["id"] == near_expiry["id"] and body["batch"]["available_quantity"] == 400
    assert body["meta"]["algorithm_version"] == "redistribution-1.0.0"
    rows = {c["recipient"]["code"]: c for c in body["candidates"]}
    dh02 = rows["NV-DH02"]
    assert dh02["status"] == "feasible" and dh02["is_preventive"] is True
    assert dh02["transfer_quantity"] == 190 and dh02["absorbable_units"] == 190
    assert dh02["recipient_gap"] == 240 and dh02["estimated_arrival_date"] == "2026-12-09"
    assert body["candidates"][0]["recipient"]["code"] == "NV-DH02"  # feasible first
    chc05 = rows["NV-CHC05"]
    assert chc05["status"] == "rejected" and chc05["reason_codes"] == [
        "STORAGE_REQUIREMENT_UNSUPPORTED"
    ]
    assert "NV-RH01" not in rows  # the donor is never its own recipient
    assert all(c["reason_codes"] for c in body["candidates"] if c["status"] == "rejected")


def test_recipient_options_unknown_batch_and_validation(client: TestClient) -> None:
    unknown = client.get(f"/api/v1/redistribution/recipient-options?batch_id={uuid.uuid4()}")
    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "NOT_FOUND"
    assert client.get("/api/v1/redistribution/recipient-options").status_code == 422
    bad = client.get(
        f"/api/v1/redistribution/recipient-options?batch_id={uuid.uuid4()}&horizon_days=3"
    )
    assert bad.status_code == 422


def test_unusable_batch_has_no_feasible_recipient(client: TestClient) -> None:
    recalled = client.get("/api/v1/inventory?status=recalled").json()["items"][0]
    body = client.get(f"/api/v1/redistribution/recipient-options?batch_id={recalled['id']}").json()
    assert body["batch"]["is_usable"] is False
    assert all(
        c["status"] == "rejected" and c["transfer_quantity"] == 0 for c in body["candidates"]
    )
    assert not any(c["status"] == "feasible" for c in body["candidates"])


# --- procurement recommendations --------------------------------------------------------------


def test_procurement_critical_pair_s1(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    """NV-CHC04 x AMX: target 60 x (14+7) + 60 x 7 = 1680; net 1680 - 150 = 1530; pack 100."""
    row = recommendation(client, fid, mid, "NV-CHC04", "AMX-500-CAP")
    assert row["recommendation_status"] == "order_recommended"
    assert (row["lead_time_days"], row["lead_time_known"]) == (14, True)
    assert (row["review_period_days"], row["planning_horizon_days"]) == (7, 21)
    assert row["adjusted_adc"] == 60.0
    assert (row["forecast_demand"], row["safety_stock"], row["target_stock"]) == (1260, 420, 1680)
    assert row["usable_available_quantity"] == 150
    assert row["qualifying_inbound_quantity"] == 0 and row["projected_expiry_loss"] == 0
    assert row["net_requirement"] == 1530
    assert row["pack_size"] == 100 and row["minimum_order_quantity"] is None
    assert row["suggested_order_quantity"] == 1600
    assert row["supplier"]["code"] == "SUP-A" and row["supplier"]["name"]
    assert row["estimated_arrival_date"] == "2026-12-21"
    assert row["projected_stockout_date"] == "2026-12-09"
    assert row["stockout_before_supplier_arrival"] is True
    assert row["reason_codes"] == [
        "PROCUREMENT_CANNOT_ARRIVE_BEFORE_STOCKOUT",
        "PACK_ROUNDING_APPLIED",
    ]


def test_procurement_moq_expiry_loss_and_conditional_inbound(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    moq = recommendation(client, fid, mid, "NV-CHC05", "OXY-10-INJ")  # raw 48 < MOQ 50
    assert (
        moq["net_requirement"],
        moq["minimum_order_quantity"],
        moq["suggested_order_quantity"],
    ) == (
        48,
        50,
        50,
    )
    assert "MOQ_APPLIED" in moq["reason_codes"]

    loss = recommendation(client, fid, mid, "NV-DH03", "MET-500-TAB")  # 500 usable, expires D+6
    assert loss["projected_expiry_loss"] == 380  # 20/day x 6 days consumed, the rest is wasted
    assert loss["net_requirement"] == 560 - 500 + 380
    assert loss["suggested_order_quantity"] == 500  # pack 100

    conditional = recommendation(client, fid, mid, "NV-CHC04", "INS-HUM-100")
    assert conditional["conditional_inbound_quantity"] == 300  # approved TRF-2026-0004, not counted
    assert conditional["qualifying_inbound_quantity"] == 0
    assert conditional["net_requirement"] == 120
    assert conditional["net_requirement_if_conditional_received"] == 0

    overdue = recommendation(client, fid, mid, "NV-CHC05", "PCM-500-TAB")
    assert overdue["qualifying_inbound_quantity"] == 0  # SHP-2026-0003 is overdue
    assert "INBOUND_OVERDUE" in [w["code"] for w in overdue["warnings"]]
    assert overdue["net_requirement"] == 2500


def test_procurement_unknown_lead_time_and_unknown_demand(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    unknown_lead = recommendation(client, fid, mid, "NV-CHC05", "MGS-500-INJ")
    assert unknown_lead["lead_time_known"] is False and unknown_lead["lead_time_days"] is None
    assert unknown_lead["estimated_arrival_date"] is None
    assert unknown_lead["supplier"] is None and unknown_lead["pack_size"] is None
    assert unknown_lead["planning_horizon_days"] == 37  # policy fallback 30 + review 7
    codes = {w["code"] for w in unknown_lead["warnings"]}
    assert {"LEAD_TIME_UNKNOWN", "SUPPLIER_PACK_DATA_UNAVAILABLE"} <= codes
    assert unknown_lead["suggested_order_quantity"] == unknown_lead["net_requirement"]

    unknown_demand = recommendation(client, fid, mid, "NV-CHC05", "ZNC-20-DTB")
    assert unknown_demand["recommendation_status"] == "not_computable"
    for field in (
        "adjusted_adc",
        "forecast_demand",
        "target_stock",
        "net_requirement",
        "suggested_order_quantity",
    ):
        assert unknown_demand[field] is None
    assert unknown_demand["usable_available_quantity"] == 150
    assert unknown_demand["projected_stockout_date"] is None
    assert "INSUFFICIENT_DEMAND_HISTORY" in unknown_demand["reason_codes"]

    zero = recommendation(client, fid, mid, "NV-CHC04", "ENA-5-TAB")  # 90 observed zero days
    assert zero["recommendation_status"] == "no_order_needed"
    assert zero["adjusted_adc"] == 0.0 and zero["target_stock"] == 0
    assert zero["net_requirement"] == 0 and zero["suggested_order_quantity"] == 0
    assert zero["stockout_before_supplier_arrival"] is False


def test_procurement_list_filters_paging_order_and_meta(
    client: TestClient, fid: dict[str, uuid.UUID]
) -> None:
    everything = client.get("/api/v1/procurement/recommendations?page_size=100")
    assert everything.status_code == 200
    body = everything.json()
    assert body["total"] == 271 and body["page"] == 1 and body["page_size"] == 100
    meta = body["meta"]
    assert meta["algorithm_version"] == "procurement-1.0.0" and meta["as_of"] == "2026-12-07"
    assert meta["policy"]["review_period_days"] == 7 and meta["limitations"]
    statuses = [r["recommendation_status"] for r in body["items"]]
    rank = {"order_recommended": 0, "not_computable": 1, "no_order_needed": 2}
    assert [rank[s] for s in statuses] == sorted(rank[s] for s in statuses)
    totals = {
        status: client.get(
            f"/api/v1/procurement/recommendations?recommendation_status={status}&page_size=1"
        ).json()["total"]
        for status in rank
    }
    assert totals == {"order_recommended": 20, "not_computable": 1, "no_order_needed": 250}
    for r in body["items"]:
        if r["recommendation_status"] == "order_recommended":
            assert (
                r["net_requirement"] > 0 and r["suggested_order_quantity"] >= r["net_requirement"]
            )
        if r["suggested_order_quantity"] is not None and r["pack_size"]:
            assert r["suggested_order_quantity"] % r["pack_size"] == 0 or r["net_requirement"] == 0

    orders = client.get(
        "/api/v1/procurement/recommendations?recommendation_status=order_recommended&page_size=5&page=2"
    ).json()
    assert orders["total"] == 20 and len(orders["items"]) == 5 and orders["page"] == 2
    per_facility = client.get(
        f"/api/v1/procurement/recommendations?facility_id={fid['NV-CHC04']}&page_size=100"
    ).json()
    assert per_facility["total"] > 0
    assert {r["facility"]["code"] for r in per_facility["items"]} == {"NV-CHC04"}
    with_supplier = next(row for row in body["items"] if row["supplier"] is not None)
    facilities = client.get("/api/v1/facilities?page_size=100").json()["items"]
    region = next(
        row["region"] for row in facilities if row["code"] == with_supplier["facility"]["code"]
    )
    filtered = client.get(
        "/api/v1/procurement/recommendations",
        params={
            "supplier": with_supplier["supplier"]["code"],
            "region": region,
            "search": with_supplier["facility"]["code"],
            "page_size": 1,
            "page": 1,
        },
    ).json()
    assert filtered["total"] >= 1 and len(filtered["items"]) == 1
    assert all(
        row["supplier"]["code"] == with_supplier["supplier"]["code"]
        and row["facility"]["code"] == with_supplier["facility"]["code"]
        for row in filtered["items"]
    )
    assert (
        client.get("/api/v1/procurement/recommendations?search=no-such-record").json()["total"] == 0
    )
    assert (
        client.get("/api/v1/procurement/recommendations?supplier=" + "x" * 101).status_code == 422
    )
    assert (
        client.get("/api/v1/procurement/recommendations?recommendation_status=bogus").status_code
        == 422
    )
    assert client.get("/api/v1/procurement/recommendations?page_size=101").status_code == 422


def test_units_are_never_summed_across_medicines(client: TestClient) -> None:
    body = client.get("/api/v1/procurement/recommendations?page_size=100").json()
    assert "total_units" not in body and "total_net_requirement" not in body["meta"]


def test_meta_endpoint_advertises_the_new_engines(client: TestClient) -> None:
    versions = client.get("/api/v1/meta").json()["algorithm_versions"]
    assert versions["redistribution"] == "redistribution-1.0.0"
    assert versions["procurement"] == "procurement-1.0.0"
