"""M6: recipient options for one batch (R8) and procurement recommendations (read side)."""

# ruff: noqa: F811, F401
from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from tests.integration.m6_support import client, fid, mid, recommendation, seeded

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
