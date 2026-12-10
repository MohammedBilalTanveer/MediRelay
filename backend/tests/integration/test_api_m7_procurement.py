"""M7: procurement proposal lifecycle, audit log and demo reset."""

# ruff: noqa: F811, F401
from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import Database
from app.main import create_app
from tests.integration.conftest import CREATOR_LABEL, REVIEWER_LABEL, authenticated_test_client
from tests.integration.m7_support import P, T, act, conflict, get, pact, procurement_body
from tests.integration.workflow_support import (
    D,
    assert_invariants,
    client,
    create_s1,
    fid,
    make_settings,
    mid,
    pair_totals,
    seeded,
)

# --- procurement ------------------------------------------------------------------------------


def test_procurement_lifecycle(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    rec = client.get(
        f"{P}/recommendations?facility_id={fid['NV-CHC04']}&medicine_id={mid['AMX-500-CAP']}"
    ).json()["items"][0]
    created = client.post(f"{P}/proposals", json=procurement_body(fid, mid, justification="Urgent"))
    assert created.status_code == 201, created.text
    proposal = created.json()
    pid = proposal["id"]
    assert proposal["status"] == "proposed" and proposal["created_source"] == "demo_ui"
    assert proposal["proposal_code"].startswith("PRO-2026-")
    assert proposal["requested_quantity"] == 1000
    assert proposal["recommended_quantity"] == rec["suggested_order_quantity"]
    assert proposal["evidence"]["recommendation_status"] == rec["recommendation_status"]
    assert proposal["evidence"]["suggested_order_quantity"] == rec["suggested_order_quantity"]
    assert any(
        w["code"] == "QUANTITY_DIFFERS_FROM_RECOMMENDATION"
        for w in proposal["evidence"]["warnings"]
    )
    assert proposal["supplier"] is not None and proposal["estimated_lead_time_days"] == 14
    assert proposal["shipment_id"] is None
    assert [h["action"] for h in proposal["history"]] == ["PROCUREMENT_PROPOSED"]
    pending = get(client, f"{P}/proposals?status=proposed")
    assert pending["total"] == 1 and pending["items"][0]["id"] == pid

    # invalid transitions from proposed
    conflict(client, f"{P}/{pid}/order-simulated", code="INVALID_STATE_TRANSITION")
    conflict(
        client,
        f"{P}/{pid}/receive-simulated",
        {"batch_number": "NB-1", "expires_on": "2028-01-01"},
        "INVALID_STATE_TRANSITION",
    )
    approved = pact(client, pid, "approve", {"comment": "ok"})
    assert approved["status"] == "approved" and approved["reviewed_by_label"] == REVIEWER_LABEL
    conflict(client, f"{P}/{pid}/approve", code="INVALID_STATE_TRANSITION")
    conflict(client, f"{P}/{pid}/reject", {"reason": "late"}, "INVALID_STATE_TRANSITION")

    ordered = pact(client, pid, "order-simulated")
    assert ordered["status"] == "ordered_simulated" and ordered["shipment_id"]
    with seeded.session() as session:
        shipment = session.execute(
            text(
                "SELECT status, quantity, expected_arrival_date, reference_code, "
                "procurement_proposal_id FROM incoming_shipments WHERE id = :id"
            ),
            {"id": ordered["shipment_id"]},
        ).one()
    assert shipment[0] == "confirmed" and shipment[1] == 1000
    assert (shipment[2] - D).days == 14
    assert shipment[3] == proposal["proposal_code"] and str(shipment[4]) == pid
    conflict(client, f"{P}/{pid}/order-simulated", code="INVALID_STATE_TRANSITION")
    conflict(client, f"{P}/{pid}/cancel", {"reason": "late"}, "INVALID_STATE_TRANSITION")

    before = pair_totals(seeded, "NV-CHC04", "AMX-500-CAP")
    bad = client.post(
        f"{P}/{pid}/receive-simulated", json={"batch_number": "NB-1", "expires_on": "2026-12-07"}
    )
    assert bad.status_code == 422  # not after the business date
    received = pact(
        client,
        pid,
        "receive-simulated",
        {"batch_number": "NB-1", "expires_on": "2028-01-01", "manufactured_on": "2026-06-01"},
    )
    assert received["status"] == "received_simulated"
    after = pair_totals(seeded, "NV-CHC04", "AMX-500-CAP")
    assert after[0] - before[0] == 1000
    conflict(
        client,
        f"{P}/{pid}/receive-simulated",
        {"batch_number": "NB-2", "expires_on": "2028-01-01"},
        "INVALID_STATE_TRANSITION",
    )
    assert pair_totals(seeded, "NV-CHC04", "AMX-500-CAP") == after
    with seeded.session() as session:
        status = session.scalar(
            text("SELECT status FROM incoming_shipments WHERE id = :id"),
            {"id": ordered["shipment_id"]},
        )
        mv = session.execute(
            text(
                "SELECT movement_type, quantity_delta FROM inventory_movements "
                "WHERE reference_id = :id"
            ),
            {"id": pid},
        ).all()
    assert status == "received" and [tuple(m) for m in mv] == [("procurement_receipt", 1000)]
    assert [h["action"] for h in get(client, f"{P}/proposals/{pid}")["history"]] == [
        "PROCUREMENT_PROPOSED",
        "PROCUREMENT_APPROVED",
        "PROCUREMENT_ORDERED_SIMULATED",
        "PROCUREMENT_RECEIVED_SIMULATED",
    ]
    assert_invariants(seeded)


def test_procurement_reject_cancel_and_validation(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    pid = client.post(f"{P}/proposals", json=procurement_body(fid, mid)).json()["id"]
    assert client.post(f"{P}/{pid}/reject", json={"reason": "x"}).status_code == 422
    rejected = pact(client, pid, "reject", {"reason": "Budget freeze"})
    assert rejected["status"] == "rejected" and rejected["status_reason"] == "Budget freeze"
    conflict(client, f"{P}/{pid}/approve", code="INVALID_STATE_TRANSITION")
    other = client.post(f"{P}/proposals", json=procurement_body(fid, mid)).json()["id"]
    pact(client, other, "approve")
    cancelled = pact(client, other, "cancel", {"reason": "Changed plan"})
    assert cancelled["status"] == "cancelled"
    assert [h["action"] for h in cancelled["history"]] == [
        "PROCUREMENT_PROPOSED",
        "PROCUREMENT_APPROVED",
        "PROCUREMENT_CANCELLED",
    ]
    assert get(client, f"{P}/proposals?facility_id={fid['NV-CHC04']}")["total"] == 2
    # validation
    assert (
        client.post(f"{P}/proposals", json=procurement_body(fid, mid, quantity=0)).status_code
        == 422
    )
    unknown = client.post(
        f"{P}/proposals", json=procurement_body(fid, mid, supplier_id=str(uuid.uuid4()))
    )
    assert unknown.status_code == 404
    nothing = client.post(
        f"{P}/proposals", json={**procurement_body(fid, mid), "facility_id": str(uuid.uuid4())}
    )
    assert nothing.status_code == 404


def test_procurement_without_supplier_cannot_be_ordered(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    """CHC05 x MGS has no supplier lead time (LEAD_TIME_UNKNOWN): approve works, order fails."""
    body = {
        "facility_id": str(fid["NV-CHC05"]),
        "medicine_id": str(mid["MGS-500-INJ"]),
        "quantity": 20,
    }
    created = client.post(f"{P}/proposals", json=body)
    assert created.status_code == 201, created.text
    pid = created.json()["id"]
    assert created.json()["supplier"] is None
    pact(client, pid, "approve")
    error = conflict(client, f"{P}/{pid}/order-simulated", code="REVALIDATION_FAILED")
    assert error["details"]["reason_codes"] == ["LEAD_TIME_UNKNOWN"]
    assert get(client, f"{P}/proposals/{pid}")["status"] == "approved"


# --- audit log ---------------------------------------------------------------------------------


def test_audit_log_filters_pagination_and_order(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    seed_total = get(client, "/api/v1/audit-logs?page_size=1")["total"]
    detail, _ = create_s1(client, fid, mid)
    act(client, detail["id"], "approve")
    log = get(client, "/api/v1/audit-logs?page_size=100")
    assert log["total"] == seed_total + 2 + len(detail["items"])
    stamps = [e["created_at"] for e in log["items"]]
    assert stamps == sorted(stamps, reverse=True)
    assert log["items"][0]["actor_type"] == "demo_operator"
    by_action = get(client, "/api/v1/audit-logs?action=TRANSFER_APPROVED")
    assert by_action["total"] == 5  # seeded 0001, 0002, 0004, 0005 plus this one
    assert get(client, "/api/v1/audit-logs?actor_type=demo_operator")["total"] == 2 + len(
        detail["items"]
    )
    assert get(client, "/api/v1/audit-logs?actor_type=seed")["total"] == seed_total - 1
    assert get(client, "/api/v1/audit-logs?actor_type=system")["total"] == 1  # DEMO_DATA_SEEDED
    by_entity = get(
        client, f"/api/v1/audit-logs?entity_type=transfer_proposal&entity_id={detail['id']}"
    )
    assert by_entity["total"] == 2
    page = get(client, "/api/v1/audit-logs?page_size=2&page=2")
    assert len(page["items"]) == 2 and page["page"] == 2
    today = D.isoformat()
    assert get(client, "/api/v1/audit-logs?from=2099-01-01")["total"] == 0
    assert get(client, "/api/v1/audit-logs?to=2000-01-01")["total"] == 0
    assert get(client, "/api/v1/audit-logs?from=2000-01-01&to=2099-12-31")["total"] == log["total"]
    assert today
    assert client.get("/api/v1/audit-logs?actor_type=nobody").status_code == 422
    assert client.post("/api/v1/audit-logs", json={}).status_code == 405


# --- demo reset --------------------------------------------------------------------------------


def test_demo_reset_restores_seed_and_audits(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    detail, _ = create_s1(client, fid, mid)
    act(client, detail["id"], "approve")
    assert (
        client.post("/api/v1/procurement/proposals", json=procurement_body(fid, mid)).status_code
        == 201
    )
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP")[1] > 0

    wrong = client.post("/api/v1/demo/reset", json={"confirm": "yes"})
    assert wrong.status_code == 422 and wrong.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.post("/api/v1/demo/reset", json={}).status_code == 422
    assert get(client, f"{T}/{detail['id']}")["status"] == "approved"  # nothing was reset

    response = client.post("/api/v1/demo/reset", json={"confirm": "RESET_DEMO_DATA"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["business_date"] == "2026-12-07" and body["reset_at"] and body["message"]

    assert client.get(f"{T}/{detail['id']}").status_code == 404
    assert get(client, f"{T}")["total"] == 7
    assert get(client, f"{P}/proposals")["total"] == 0
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP")[1] == 0
    summary = get(client, "/api/v1/dashboard/summary")
    counts = summary["kpis"]["stockout_risk_counts"]
    assert counts["critical"] == 15
    forecast = get(client, "/api/v1/forecasts/stockout?page_size=1")
    assert forecast["total"] == 271
    log = get(client, "/api/v1/audit-logs?action=DEMO_DATA_RESET")
    assert log["total"] == 1
    entry = log["items"][0]
    assert entry["actor_type"] == "demo_operator"
    assert entry["actor_label"] == CREATOR_LABEL
    assert entry["after_state"]["business_date"] == "2026-12-07"
    assert get(client, "/api/v1/audit-logs?page_size=1")["items"][0]["action"] == "DEMO_DATA_RESET"
    assert_invariants(seeded)


def test_demo_reset_refused_in_production(seeded: Database, test_database_url: str) -> None:
    settings = make_settings(test_database_url).model_copy(update={"app_env": "production"})
    client = authenticated_test_client(
        TestClient(create_app(settings, database=seeded), raise_server_exceptions=False)
    )
    response = client.post("/api/v1/demo/reset", json={"confirm": "RESET_DEMO_DATA"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "DEMO_ACTIONS_DISABLED"
