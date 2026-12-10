"""M7: transfer creation, lifecycle and receipt.

Every test starts from a freshly reseeded database (see `workflow_support`) and the module
restores the seed when it finishes.
"""

# ruff: noqa: F811, F401
from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import Database
from app.main import create_app
from app.models import InventoryBatch, InventoryMovement
from tests.integration.conftest import CREATOR_LABEL, REVIEWER_LABEL, authenticated_test_client
from tests.integration.m7_support import P, T, act, actions, conflict, get
from tests.integration.workflow_support import (
    D,
    Json,
    assert_invariants,
    batch_ids,
    client,
    create_s1,
    fid,
    make_settings,
    mid,
    pair_totals,
    s1_body,
    seeded,
    transfer_id,
)

# --- demo boundary --------------------------------------------------------------------------


def test_readonly_mode_rejects_every_mutation(
    seeded: Database, test_database_url: str, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    app = create_app(make_settings(test_database_url, "readonly"), database=seeded)
    client = authenticated_test_client(TestClient(app, raise_server_exceptions=False))
    some = str(uuid.uuid4())
    transfer_body = {
        "donor_facility_id": str(fid["NV-DH02"]),
        "recipient_facility_id": str(fid["NV-CHC04"]),
        "medicine_id": str(mid["AMX-500-CAP"]),
        "items": [{"inventory_batch_id": some, "quantity": 1}],
    }
    routes: list[tuple[str, Json]] = [
        (T, transfer_body),
        (f"{T}/{some}/approve", {}),
        (f"{T}/{some}/reject", {"reason": "not needed"}),
        (f"{T}/{some}/cancel", {"reason": "not needed"}),
        (f"{T}/{some}/dispatch-simulated", {}),
        (f"{T}/{some}/receive-simulated", {}),
        (
            f"{P}/proposals",
            {
                "facility_id": str(fid["NV-CHC04"]),
                "medicine_id": str(mid["AMX-500-CAP"]),
                "quantity": 5,
            },
        ),
        (f"{P}/{some}/approve", {}),
        (f"{P}/{some}/reject", {"reason": "not needed"}),
        (f"{P}/{some}/cancel", {"reason": "not needed"}),
        (f"{P}/{some}/order-simulated", {}),
        (
            f"{P}/{some}/receive-simulated",
            {"batch_number": "B1", "expires_on": "2030-01-01"},
        ),
        (f"/api/v1/inventory/batches/{some}/status", {"status": "blocked", "reason": "testing"}),
        ("/api/v1/demo/reset", {"confirm": "RESET_DEMO_DATA"}),
    ]
    for url, body in routes:
        response = client.post(url, json=body)
        assert response.status_code == 403, (url, response.text)
        assert response.json()["error"]["code"] == "DEMO_ACTIONS_DISABLED", url
    # reads still work
    assert client.get(T).status_code == 200


# --- transfer creation (T2) ------------------------------------------------------------------


def test_create_transfer_stores_engine_evidence(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    before = pair_totals(seeded, "NV-DH02", "AMX-500-CAP")
    detail, quantity = create_s1(client, fid, mid)
    assert detail["status"] == "proposed"
    assert detail["created_source"] == "demo_ui"
    assert detail["proposed_quantity"] == quantity == sum(i["quantity"] for i in detail["items"])
    assert detail["donor"]["code"] == "NV-DH02" and detail["recipient"]["code"] == "NV-CHC04"
    assert (
        detail["proposal_code"].startswith("TRF-2026-")
        and detail["proposal_code"] > "TRF-2026-0007"
    )
    assert detail["evidence"]["donor"]["code"] == "NV-DH02"
    assert detail["evidence"]["status"] == "feasible"
    assert detail["algorithm_version"] == "redistribution-1.0.0"
    assert detail["reviewed_by_label"] is None and detail["reservations"] == []
    assert detail["revalidation"]["passed"] is True
    assert actions(detail) == ["TRANSFER_PROPOSED"]
    assert detail["history"][0]["actor_type"] == "demo_operator"
    assert detail["history"][0]["actor_label"] == CREATOR_LABEL
    # creation never reserves
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP") == before
    # detail and list agree
    assert get(client, f"{T}/{detail['id']}")["proposal_code"] == detail["proposal_code"]
    listing = get(client, f"{T}?status=proposed&medicine_id={mid['AMX-500-CAP']}")
    assert [i["id"] for i in listing["items"]] == [detail["id"]]
    assert_invariants(seeded)


def test_create_transfer_rejects_breach_ineligible_and_oversized(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    body, quantity = s1_body(client, fid, mid)

    def fails(payload: Json) -> list[str]:
        response = client.post(T, json=payload)
        assert response.status_code == 422, response.text
        error = response.json()["error"]
        assert error["code"] == "PROPOSAL_VALIDATION_FAILED"
        assert error["details"]["failed_checks"]
        codes: list[str] = error["details"]["reason_codes"]
        return codes

    first = body["items"][0]
    # exceeds the donor surplus (protected stock) and the batch availability
    huge = {**body, "items": [{**first, "quantity": 10_000_000}]}
    codes = fails(huge)
    assert "DONOR_PROTECTED_STOCK_BREACH" in codes
    assert "INSUFFICIENT_TRANSFERABLE_QUANTITY" in codes
    # within the batch but above what the engine allows in total
    over = {**body, "items": [{**first, "quantity": quantity + 1}]}
    assert fails(over)
    # medicine mismatch (M3): a batch of another medicine
    other = batch_ids(seeded, "NV-DH02", "MET-500-TAB")[0]
    mismatch = {**body, "items": [{"inventory_batch_id": str(other), "quantity": 1}]}
    assert "MEDICINE_PRESENTATION_MISMATCH" in fails(mismatch)
    # batch held by another facility
    foreign = batch_ids(seeded, "NV-RH01", "AMX-500-CAP")
    if foreign:
        wrong = {**body, "items": [{"inventory_batch_id": str(foreign[0]), "quantity": 1}]}
        assert "NO_ELIGIBLE_BATCH" in fails(wrong)
    # unknown batch
    ghost = {**body, "items": [{"inventory_batch_id": str(uuid.uuid4()), "quantity": 1}]}
    assert "NO_ELIGIBLE_BATCH" in fails(ghost)
    # duplicate batch lines
    dup = {**body, "items": [first, first]}
    assert "NO_ELIGIBLE_BATCH" in fails(dup)
    # a blocked batch is ineligible immediately (B5)
    batch = uuid.UUID(first["inventory_batch_id"])
    r = client.post(
        f"/api/v1/inventory/batches/{batch}/status",
        json={"status": "quarantined", "reason": "check"},
    )
    assert r.status_code == 200, r.text
    assert "BATCH_QUARANTINED" in fails({**body, "items": [first]})
    # schema-level errors
    bad = client.post(T, json={**body, "items": []})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "VALIDATION_ERROR"
    same = client.post(T, json={**body, "recipient_facility_id": body["donor_facility_id"]})
    assert same.status_code == 422
    missing = client.post(T, json={**body, "medicine_id": str(uuid.uuid4())})
    assert missing.status_code == 404
    assert get(client, T + "?status=proposed")["total"] == 2  # only the two seeded proposals
    assert_invariants(seeded)


# --- lifecycle: approve -> dispatch -> receive ------------------------------------------------


def test_full_lifecycle_quantities_reconcile(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    donor_before = pair_totals(seeded, "NV-DH02", "AMX-500-CAP")
    recipient_before = pair_totals(seeded, "NV-CHC04", "AMX-500-CAP")
    detail, q = create_s1(client, fid, mid)
    tid = detail["id"]

    approved = act(client, tid, "approve", {"comment": "go"})
    assert approved["status"] == "approved"
    assert approved["reviewed_by_label"] == REVIEWER_LABEL and approved["reviewed_at"]
    assert [r["status"] for r in approved["reservations"]] == ["active"] * len(detail["items"])
    assert sum(r["quantity"] for r in approved["reservations"]) == q
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP") == (donor_before[0], donor_before[1] + q)
    assert approved["revalidation"]["passed"] is True  # own reservation is not double counted
    assert_invariants(seeded)

    # approving again: 409 and nothing is reserved twice
    err = conflict(client, f"{T}/{tid}/approve", code="INVALID_STATE_TRANSITION")
    assert err["details"]["current_status"] == "approved"
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP") == (donor_before[0], donor_before[1] + q)

    # invalid transitions from approved
    conflict(client, f"{T}/{tid}/reject", {"reason": "too late"}, "INVALID_STATE_TRANSITION")
    conflict(client, f"{T}/{tid}/receive-simulated", {}, "INVALID_STATE_TRANSITION")

    dispatched = act(client, tid, "dispatch-simulated")
    assert dispatched["status"] == "dispatched_simulated"
    assert dispatched["expected_arrival_date"] is not None
    assert [r["status"] for r in dispatched["reservations"]] == ["consumed"] * len(detail["items"])
    assert dispatched["revalidation"] is None
    donor_after = pair_totals(seeded, "NV-DH02", "AMX-500-CAP")
    assert donor_after == (donor_before[0] - q, donor_before[1])  # on_hand drops, reserved released
    conflict(client, f"{T}/{tid}/dispatch-simulated", {}, "INVALID_STATE_TRANSITION")
    conflict(client, f"{T}/{tid}/cancel", {"reason": "too late"}, "INVALID_STATE_TRANSITION")
    conflict(client, f"{T}/{tid}/approve", {}, "INVALID_STATE_TRANSITION")
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP") == donor_after
    assert_invariants(seeded)

    received = act(client, tid, "receive-simulated")
    assert received["status"] == "received_simulated"
    recipient_after = pair_totals(seeded, "NV-CHC04", "AMX-500-CAP")
    assert recipient_after[0] - recipient_before[0] == q == donor_before[0] - donor_after[0]
    assert recipient_after[1] == recipient_before[1]
    conflict(client, f"{T}/{tid}/receive-simulated", {}, "INVALID_STATE_TRANSITION")
    assert pair_totals(seeded, "NV-CHC04", "AMX-500-CAP") == recipient_after  # exactly once
    assert_invariants(seeded)

    # recipient batches carry the donor batch numbers / expiry and the proposal as source
    with seeded.session() as session:
        rows = session.execute(
            text(
                "SELECT b.batch_number, b.expires_on, b.source_reference, b.on_hand_quantity "
                "FROM inventory_batches b JOIN facilities f ON f.id = b.facility_id "
                "WHERE f.code = 'NV-CHC04' AND b.source_reference = :code"
            ),
            {"code": detail["proposal_code"]},
        ).all()
        assert sum(r[3] for r in rows) == q
        donor_numbers = {i["batch_number"] for i in detail["items"]}
        assert {r[0] for r in rows} == donor_numbers
        movements = session.execute(
            text(
                "SELECT movement_type, quantity_delta, actor_label, business_date "
                "FROM inventory_movements WHERE reference_id = :id ORDER BY created_at"
            ),
            {"id": tid},
        ).all()
    kinds = [m[0] for m in movements]
    assert (
        kinds.count("transfer_dispatch") == kinds.count("transfer_receipt") == len(detail["items"])
    )
    assert sum(m[1] for m in movements) == 0
    assert {m[2] for m in movements} == {CREATOR_LABEL} and {m[3] for m in movements} == {D}

    # audit history matches the transitions (chronological)
    final = get(client, f"{T}/{tid}")
    n = len(detail["items"])
    assert actions(final) == [
        "TRANSFER_PROPOSED",
        "TRANSFER_APPROVED",
        *["RESERVATION_CREATED"] * n,
        "TRANSFER_DISPATCHED_SIMULATED",
        *["RESERVATION_CONSUMED"] * n,
        "TRANSFER_RECEIVED_SIMULATED",
    ]
    states = [(h["before_state"], h["after_state"]) for h in final["history"]]
    assert states[1][0]["status"] == "proposed" and states[1][1]["status"] == "approved"
    assert states[0][0] is None
    # and the global audit log shows them newest first
    log = get(client, f"/api/v1/audit-logs?entity_id={tid}")
    assert [e["action"] for e in log["items"]] == [
        "TRANSFER_RECEIVED_SIMULATED",
        "TRANSFER_DISPATCHED_SIMULATED",
        "TRANSFER_APPROVED",
        "TRANSFER_PROPOSED",
    ]


def test_receive_increases_existing_batch_and_detects_identity_conflict(
    client: TestClient, seeded: Database
) -> None:
    tid = transfer_id(client, "TRF-2026-0005")  # seeded dispatched: CMS07 -> CHC04 PCM, 500 units
    assert get(client, f"{T}/{tid}")["status"] == "dispatched_simulated"
    donor = batch_ids(seeded, "NV-CMS07", "PCM-500-TAB")[0]
    with seeded.session() as session:
        src = session.get(InventoryBatch, donor)
        assert src is not None
        number, expires = src.batch_number, src.expires_on
        recipient = session.scalar(text("SELECT id FROM facilities WHERE code = 'NV-CHC04'"))
        medicine = session.scalar(text("SELECT id FROM medicines WHERE code = 'PCM-500-TAB'"))
        existing = InventoryBatch(
            id=uuid.uuid4(),
            facility_id=recipient,
            medicine_id=medicine,
            batch_number=number,
            expires_on=expires.replace(year=expires.year + 1),
            on_hand_quantity=0,
            reserved_quantity=0,
            status="available",
        )
        session.add(existing)
        session.commit()
        existing_id = existing.id
    conflict(client, f"{T}/{tid}/receive-simulated", {}, "BATCH_IDENTITY_CONFLICT")
    assert get(client, f"{T}/{tid}")["status"] == "dispatched_simulated"
    with seeded.session() as session:
        batch = session.get(InventoryBatch, existing_id)
        assert batch is not None
        batch.expires_on = expires
        session.add(
            # keep I2: opening balance for the empty batch is zero
            InventoryMovement(
                id=uuid.uuid4(),
                inventory_batch_id=batch.id,
                movement_type="opening_balance",
                quantity_delta=0,
                business_date=D,
            )
        )
        session.commit()
    before = pair_totals(seeded, "NV-CHC04", "PCM-500-TAB")
    received = act(client, tid, "receive-simulated")
    assert received["status"] == "received_simulated"
    after = pair_totals(seeded, "NV-CHC04", "PCM-500-TAB")
    assert after[0] - before[0] == 500
    with seeded.session() as session:
        assert session.get(InventoryBatch, existing_id).on_hand_quantity == 500  # type: ignore[union-attr]
    assert_invariants(seeded)
