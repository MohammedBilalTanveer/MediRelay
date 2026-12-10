"""M7: transfer rejection, revalidation, dispatch guards, listing and batch status rules."""

# ruff: noqa: F811, F401
from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.db.session import Database
from app.models import InventoryBatch, InventoryMovement
from tests.integration.conftest import REVIEWER_LABEL
from tests.integration.m7_support import P, T, act, actions, conflict, get
from tests.integration.workflow_support import (
    assert_invariants,
    batch_ids,
    client,
    create_s1,
    fid,
    mid,
    pair_totals,
    seeded,
    transfer_id,
)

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
