"""M7: transfer / procurement workflows, batch status, audit log and demo reset.

Every test starts from a freshly reseeded database (see `workflow_support`) and the module
restores the seed when it finishes.
"""

# ruff: noqa: F811, F401
from __future__ import annotations

import uuid
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.db.session import Database
from app.main import create_app
from app.models import InventoryBatch, InventoryMovement
from tests.integration.conftest import (
    CREATOR_LABEL,
    REVIEWER_LABEL,
    authenticated_test_client,
)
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

T = "/api/v1/transfers"
P = "/api/v1/procurement"


def actions(detail: Json) -> list[str]:
    return [h["action"] for h in detail["history"]]


def get(client: TestClient, url: str) -> Json:
    response = client.get(url)
    assert response.status_code == 200, response.text
    body: Json = response.json()
    return body


def act(client: TestClient, tid: str, action: str, body: Json | None = None, ok: int = 200) -> Json:
    response = client.post(f"{T}/{tid}/{action}", json=body or {})
    assert response.status_code == ok, response.text
    result: Json = response.json()
    return result


def conflict(client: TestClient, url: str, body: Json | None = None, code: str = "") -> Json:
    response = client.post(url, json=body or {})
    assert response.status_code == 409, response.text
    error: Json = response.json()["error"]
    if code:
        assert error["code"] == code
    return error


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


# --- reject / cancel -------------------------------------------------------------------------


def test_reject_and_cancel_release_everything(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    before = pair_totals(seeded, "NV-DH02", "AMX-500-CAP")
    detail, _ = create_s1(client, fid, mid)
    tid = detail["id"]
    short = client.post(f"{T}/{tid}/reject", json={"reason": "no"})
    assert short.status_code == 422 and short.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.post(f"{T}/{tid}/cancel", json={}).status_code == 422
    rejected = act(client, tid, "reject", {"reason": "Stock count disagrees"})
    assert rejected["status"] == "rejected" and rejected["status_reason"] == "Stock count disagrees"
    assert rejected["reviewed_by_label"] == REVIEWER_LABEL
    assert actions(rejected) == ["TRANSFER_PROPOSED", "TRANSFER_REJECTED"]
    assert rejected["history"][-1]["reason"] == "Stock count disagrees"
    for action in ("approve", "reject", "cancel", "dispatch-simulated", "receive-simulated"):
        body = {"reason": "again"} if action in ("reject", "cancel") else {}
        conflict(client, f"{T}/{tid}/{action}", body, "INVALID_STATE_TRANSITION")
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP") == before

    # cancel a proposed transfer (no reservations to release)
    other, _ = create_s1(client, fid, mid)
    cancelled = act(client, other["id"], "cancel", {"reason": "Superseded plan"})
    assert cancelled["status"] == "cancelled"
    assert actions(cancelled) == ["TRANSFER_PROPOSED", "TRANSFER_CANCELLED"]

    # cancel an approved transfer: reservations are released
    third, q = create_s1(client, fid, mid)
    act(client, third["id"], "approve")
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP")[1] == before[1] + q
    released = act(client, third["id"], "cancel", {"reason": "Recipient restocked"})
    assert released["status"] == "cancelled"
    assert [r["status"] for r in released["reservations"]] == ["released"] * len(third["items"])
    assert all(r["released_at"] for r in released["reservations"])
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP") == before
    n = len(third["items"])
    assert actions(released) == [
        "TRANSFER_PROPOSED",
        "TRANSFER_APPROVED",
        *["RESERVATION_CREATED"] * n,
        "TRANSFER_CANCELLED",
        *["RESERVATION_RELEASED"] * n,
    ]
    conflict(client, f"{T}/{third['id']}/dispatch-simulated", {}, "INVALID_STATE_TRANSITION")
    assert_invariants(seeded)


def test_competing_proposals_second_approval_fails_revalidation(
    client: TestClient, seeded: Database
) -> None:
    """S10: CMS07 can cover only one of the two seeded 400-unit proposals."""
    first, second = transfer_id(client, "TRF-2026-0006"), transfer_id(client, "TRF-2026-0007")
    assert get(client, f"{T}/{first}")["revalidation"]["passed"] is True
    assert get(client, f"{T}/{second}")["revalidation"]["passed"] is True
    act(client, first, "approve")
    assert pair_totals(seeded, "NV-CMS07", "ALU-20-120") == (600, 400)
    error = conflict(client, f"{T}/{second}/approve", code="REVALIDATION_FAILED")
    assert "DONOR_PROTECTED_STOCK_BREACH" in error["details"]["reason_codes"]
    assert error["details"]["failed_checks"]
    after = get(client, f"{T}/{second}")
    assert after["status"] == "proposed" and after["reservations"] == []
    assert after["revalidation"]["passed"] is False
    assert actions(after) == ["TRANSFER_PROPOSED"]
    assert pair_totals(seeded, "NV-CMS07", "ALU-20-120") == (600, 400)
    assert_invariants(seeded)


def test_batch_blocked_after_approval_blocks_dispatch(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    detail, _ = create_s1(client, fid, mid)
    tid = detail["id"]
    act(client, tid, "approve")
    batch = detail["items"][0]["inventory_batch_id"]
    r = client.post(
        f"/api/v1/inventory/batches/{batch}/status", json={"status": "damaged", "reason": "dropped"}
    )
    assert r.status_code == 200 and r.json()["status"] == "damaged"
    # the reservation stays active (I3) but the batch is no longer usable (B5)
    assert get(client, f"{T}/{tid}")["revalidation"]["passed"] is False
    error = conflict(client, f"{T}/{tid}/dispatch-simulated", code="REVALIDATION_FAILED")
    assert "BATCH_DAMAGED" in error["details"]["reason_codes"]
    assert get(client, f"{T}/{tid}")["status"] == "approved"
    cancelled = act(client, tid, "cancel", {"reason": "Batch damaged"})
    assert cancelled["status"] == "cancelled"
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP")[1] == 0
    assert_invariants(seeded)


def test_dispatch_rejects_a_reservation_that_no_longer_matches_the_item(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    """T8 defence in depth: a reservation altered outside the workflow must block dispatch."""
    detail, _ = create_s1(client, fid, mid)
    tid = detail["id"]
    act(client, tid, "approve")
    before = pair_totals(seeded, "NV-DH02", "AMX-500-CAP")
    with seeded.session() as session:
        session.execute(
            text(
                "UPDATE stock_reservations SET quantity = quantity - 1 "
                "WHERE transfer_proposal_id = :tid AND status = 'active'"
            ),
            {"tid": tid},
        )
        session.commit()

    error = conflict(client, f"{T}/{tid}/dispatch-simulated", code="REVALIDATION_FAILED")
    checks = [c["check"] for c in error["details"]["failed_checks"]]
    assert checks and set(checks) == {"reservation_quantity"}
    assert error["details"]["reason_codes"] == ["STOCK_ALREADY_RESERVED"]

    after = get(client, f"{T}/{tid}")
    assert after["status"] == "approved"
    assert "TRANSFER_DISPATCHED_SIMULATED" not in actions(after)
    assert pair_totals(seeded, "NV-DH02", "AMX-500-CAP") == before
    with seeded.session() as session:
        movements = session.scalars(
            select(InventoryMovement).where(InventoryMovement.reference_id == uuid.UUID(tid))
        ).all()
        assert movements == []
        # Restore the reservation so the module's invariant checks stay meaningful.
        session.execute(
            text(
                "UPDATE stock_reservations SET quantity = quantity + 1 "
                "WHERE transfer_proposal_id = :tid AND status = 'active'"
            ),
            {"tid": tid},
        )
        session.commit()
    act(client, tid, "cancel", {"reason": "Reservation tampering test"})
    assert_invariants(seeded)


def test_unknown_ids_are_404(client: TestClient) -> None:
    ghost = uuid.uuid4()
    assert client.get(f"{T}/{ghost}").status_code == 404
    assert client.post(f"{T}/{ghost}/approve", json={}).status_code == 404
    assert client.post(f"{P}/{ghost}/approve", json={}).status_code == 404
    assert client.get(f"{P}/proposals/{ghost}").status_code == 404
    r = client.post(
        f"/api/v1/inventory/batches/{ghost}/status", json={"status": "blocked", "reason": "test"}
    )
    assert r.status_code == 404


def test_transfer_list_filters_and_pagination(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    everything = get(client, f"{T}?page_size=100")
    assert everything["total"] == 7
    page = get(client, f"{T}?page_size=3&page=3")
    assert len(page["items"]) == 1 and page["page"] == 3 and page["total"] == 7
    by_status = get(client, f"{T}?status=received_simulated")
    assert by_status["total"] == 2
    by_facility = get(client, f"{T}?facility_id={fid['NV-CHC05']}")
    assert {i["proposal_code"] for i in by_facility["items"]} == {"TRF-2026-0002", "TRF-2026-0007"}
    by_medicine = get(client, f"{T}?medicine_id={mid['ALU-20-120']}")
    assert by_medicine["total"] == 2
    assert client.get(f"{T}?status=bogus").status_code == 422
    seeded_detail = get(client, f"{T}/{transfer_id(client, 'TRF-2026-0001')}")
    assert seeded_detail["status"] == "received_simulated"
    assert seeded_detail["revalidation"] is None
    assert "TRANSFER_RECEIVED_SIMULATED" in actions(seeded_detail)


# --- batch status ------------------------------------------------------------------------------


def test_batch_status_rules(client: TestClient, seeded: Database) -> None:
    recalled = batch_ids(seeded, "NV-DH02", "SAL-100-INH")
    with seeded.session() as session:
        recalled_id = session.scalar(
            select(InventoryBatch.id).where(
                InventoryBatch.id.in_(recalled), InventoryBatch.status == "recalled"
            )
        )
        available_id = session.scalar(
            select(InventoryBatch.id).where(
                InventoryBatch.id.in_(recalled), InventoryBatch.status == "available"
            )
        )
    url = "/api/v1/inventory/batches/{}/status"
    # D-045 / I4: a recalled batch never returns to available
    error = conflict(
        client, url.format(recalled_id), {"status": "available", "reason": "Recall lifted"}
    )
    assert error["code"] == "INVALID_STATE_TRANSITION"
    assert get(client, f"/api/v1/inventory/batches/{recalled_id}")["status"] == "recalled"
    # same-status is not a transition
    conflict(client, url.format(available_id), {"status": "available", "reason": "No change"})
    # a reason is required (3-500 chars) and the status must be a known one
    for payload in (
        {"status": "blocked", "reason": "ab"},
        {"status": "blocked"},
        {"status": "blocked", "reason": "x" * 501},
        {"status": "missing", "reason": "valid reason"},
    ):
        r = client.post(url.format(available_id), json=payload)
        assert r.status_code == 422, payload
    # available -> quarantined -> available works and is audited with before/after state
    row = client.post(url.format(available_id), json={"status": "quarantined", "reason": "Inspect"})
    assert row.status_code == 200, row.text
    assert row.json()["status"] == "quarantined" and row.json()["is_usable"] is False
    back = client.post(url.format(available_id), json={"status": "available", "reason": "Cleared"})
    assert back.status_code == 200 and back.json()["is_usable"] is True
    log = get(client, f"/api/v1/audit-logs?entity_id={available_id}&action=BATCH_STATUS_CHANGED")
    assert [e["after_state"]["status"] for e in log["items"]] == ["available", "quarantined"]
    assert log["items"][0]["before_state"]["status"] == "quarantined"
    assert log["items"][0]["reason"] == "Cleared"
    assert log["items"][0]["actor_type"] == "demo_operator"
    # recalled may move to another blocked status (only un-recall is forbidden)
    moved = client.post(url.format(recalled_id), json={"status": "damaged", "reason": "Destroyed"})
    assert moved.status_code == 200
    # a recall is excluded from usable quantity immediately
    ok = client.post(url.format(available_id), json={"status": "recalled", "reason": "New recall"})
    assert ok.status_code == 200 and ok.json()["is_usable"] is False
    conflict(client, url.format(available_id), {"status": "available", "reason": "Oops"})
    assert_invariants(seeded)


# --- procurement ------------------------------------------------------------------------------


def procurement_body(fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID], **extra: Any) -> Json:
    return {
        "facility_id": str(fid["NV-CHC04"]),
        "medicine_id": str(mid["AMX-500-CAP"]),
        "quantity": 1000,
        **extra,
    }


def pact(
    client: TestClient, pid: str, action: str, body: Json | None = None, ok: int = 200
) -> Json:
    response = client.post(f"{P}/{pid}/{action}", json=body or {})
    assert response.status_code == ok, response.text
    result: Json = response.json()
    return result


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
