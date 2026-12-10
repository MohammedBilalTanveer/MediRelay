"""M6: redistribution options (read side).

Runs against the seeded PostgreSQL test database at the pinned business date 2026-12-07. Scenario
numbers (S1-S10) are documented in app/seed/scenarios.py; values pinned here were observed from
the real endpoints and cross-checked by hand against that document.
"""

# ruff: noqa: F811, F401
from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from tests.integration.m6_support import by_donor, client, fid, mid, options, seeded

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
