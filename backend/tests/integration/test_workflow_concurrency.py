# ruff: noqa: F811, F401
"""Concurrent workflow actions on a real PostgreSQL database (T3, T8).

Two DB sessions race for the same donor batch units; row locks (proposal first, then batches
ordered by id) serialise them and the loser revalidates against the winner's reservation.
"""

from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.algorithms.types import Policy
from app.db.session import Database
from app.main import create_app
from app.seed.loader import load_seed
from tests.integration.conftest import (
    attribute_seeded_proposals,
    authenticated_test_client,
)
from tests.integration.workflow_support import (
    D,
    assert_invariants,
    client,
    make_settings,
    pair_totals,
    seeded,
    transfer_id,
)

T = "/api/v1/transfers"


def race(client: TestClient, calls: list[tuple[str, dict[str, str]]]) -> list[tuple[int, str]]:
    """Fire all POSTs at once from separate threads; return (status, error code) per call."""
    barrier = threading.Barrier(len(calls))

    def fire(call: tuple[str, dict[str, str]]) -> tuple[int, str]:
        barrier.wait()
        response = client.post(call[0], json=call[1])
        code = (
            response.json().get("error", {}).get("code", "") if response.status_code >= 400 else ""
        )
        return response.status_code, code

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(fire, calls))


def test_concurrent_approvals_of_competing_proposals_cannot_over_allocate(
    client: TestClient, seeded: Database
) -> None:
    """S10: CMS07 has 600 units and a 105 protected quantity; only one 400-unit proposal fits."""
    for _ in range(3):
        with seeded.session() as session:
            load_seed(session, D)
        attribute_seeded_proposals(seeded, client.app.state.integration_test_creator_user_id)
        first = transfer_id(client, "TRF-2026-0006")
        second = transfer_id(client, "TRF-2026-0007")
        results = race(client, [(f"{T}/{first}/approve", {}), (f"{T}/{second}/approve", {})])
        assert sorted(code for code, _ in results) == [200, 409], results
        assert [c for s, c in results if s == 409] == ["REVALIDATION_FAILED"]
        assert pair_totals(seeded, "NV-CMS07", "ALU-20-120") == (600, 400)
        with seeded.session() as session:
            approved = session.scalar(
                text(
                    "SELECT count(*) FROM transfer_proposals "
                    "WHERE proposal_code IN ('TRF-2026-0006', 'TRF-2026-0007') "
                    "AND status = 'approved'"
                )
            )
            active = session.scalar(
                text(
                    "SELECT count(*) FROM stock_reservations r "
                    "JOIN transfer_proposals p ON p.id = r.transfer_proposal_id "
                    "WHERE p.proposal_code IN ('TRF-2026-0006', 'TRF-2026-0007') "
                    "AND r.status = 'active'"
                )
            )
        assert approved == 1 and active == 1
        assert_invariants(seeded)


def test_concurrent_duplicate_approve_reserves_once(client: TestClient, seeded: Database) -> None:
    with seeded.session() as session:
        load_seed(session, D)
    attribute_seeded_proposals(seeded, client.app.state.integration_test_creator_user_id)
    tid = transfer_id(client, "TRF-2026-0006")
    results = race(client, [(f"{T}/{tid}/approve", {})] * 4)
    assert sorted(s for s, _ in results) == [200, 409, 409, 409], results
    assert {c for s, c in results if s == 409} == {"INVALID_STATE_TRANSITION"}
    assert pair_totals(seeded, "NV-CMS07", "ALU-20-120") == (600, 400)
    detail = client.get(f"{T}/{tid}").json()
    assert [r["status"] for r in detail["reservations"]] == ["active"]
    assert [h["action"] for h in detail["history"]].count("TRANSFER_APPROVED") == 1
    assert_invariants(seeded)


def test_concurrent_cancel_and_approve_end_consistent(client: TestClient, seeded: Database) -> None:
    with seeded.session() as session:
        load_seed(session, D)
    attribute_seeded_proposals(seeded, client.app.state.integration_test_creator_user_id)
    tid = transfer_id(client, "TRF-2026-0006")
    calls = [(f"{T}/{tid}/approve", {}), (f"{T}/{tid}/cancel", {"reason": "racing cancel"})]
    results = race(client, calls)
    assert all(s in (200, 409) for s, _ in results), results
    status = client.get(f"{T}/{tid}").json()["status"]
    assert status in ("approved", "cancelled")
    expected_reserved = 400 if status == "approved" else 0
    assert pair_totals(seeded, "NV-CMS07", "ALU-20-120")[1] == expected_reserved
    assert_invariants(seeded)


def test_lock_timeout_reports_concurrent_modification(
    seeded: Database, test_database_url: str
) -> None:
    with seeded.session() as session:
        load_seed(session, D)
    app = create_app(
        make_settings(test_database_url), database=seeded, policy=Policy(lock_timeout_ms=300)
    )
    client = authenticated_test_client(TestClient(app, raise_server_exceptions=False))
    tid = transfer_id(client, "TRF-2026-0006")
    with seeded.engine.begin() as holder:
        holder.execute(
            text(
                "SELECT b.id FROM inventory_batches b JOIN facilities f ON f.id = b.facility_id "
                "JOIN medicines m ON m.id = b.medicine_id "
                "WHERE f.code = 'NV-CMS07' AND m.code = 'ALU-20-120' FOR UPDATE"
            )
        )
        response = client.post(f"{T}/{tid}/approve", json={})
        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "CONCURRENT_MODIFICATION"
    detail = client.get(f"{T}/{tid}").json()
    assert detail["status"] == "proposed" and detail["reservations"] == []
    assert pair_totals(seeded, "NV-CMS07", "ALU-20-120") == (600, 0)
    # once the lock is released the same action succeeds
    ok = client.post(f"{T}/{tid}/approve", json={})
    assert ok.status_code == 200, ok.text
    assert pair_totals(seeded, "NV-CMS07", "ALU-20-120") == (600, 400)
    assert uuid.UUID(tid)
    assert_invariants(seeded)
