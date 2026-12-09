"""Shared helpers for the M7 workflow tests (mutating modules restore the seed when done).

All integration modules share ONE seeded test database. Mutating modules therefore use the
module-scoped `seeded` fixture (reseeds before and after) and reseed before every test through
`client`, so pinned read-only tests in other modules still pass in a full-suite run.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
from app.models import Facility, InventoryBatch, Medicine
from app.seed.loader import load_seed
from tests.integration.conftest import alembic_config, authenticated_test_client

D = date(2026, 12, 7)
Json = dict[str, Any]


def make_settings(url: str, mode: str = "demo") -> Settings:
    return Settings(  # type: ignore[call-arg]
        _env_file=None,
        app_env="test",
        app_mode=mode,
        app_business_date=D,
        database_url=url,
        cors_origins=["http://localhost:5173"],
    )


@pytest.fixture(scope="module")
def seeded(test_database_url: str) -> Iterator[Database]:
    command.upgrade(alembic_config(test_database_url), "head")
    db = Database(test_database_url)
    with db.session() as session:
        load_seed(session, D)
    yield db
    with db.session() as session:
        load_seed(session, D)
    db.dispose()


@pytest.fixture
def client(seeded: Database, test_database_url: str) -> TestClient:
    """Demo-mode client on a freshly reseeded database."""
    with seeded.session() as session:
        load_seed(session, D)
    app = create_app(make_settings(test_database_url), database=seeded)
    return authenticated_test_client(TestClient(app, raise_server_exceptions=False))


@pytest.fixture(scope="module")
def fid(seeded: Database) -> dict[str, uuid.UUID]:
    with seeded.session() as session:
        return {f.code: f.id for f in session.scalars(select(Facility))}


@pytest.fixture(scope="module")
def mid(seeded: Database) -> dict[str, uuid.UUID]:
    with seeded.session() as session:
        return {m.code: m.id for m in session.scalars(select(Medicine))}


def batch_ids(db: Database, facility: str, medicine: str) -> list[uuid.UUID]:
    """Batch ids of one pair ordered by expiry."""
    with db.session() as session:
        rows = session.scalars(
            select(InventoryBatch)
            .join(Facility, Facility.id == InventoryBatch.facility_id)
            .join(Medicine, Medicine.id == InventoryBatch.medicine_id)
            .where(Facility.code == facility, Medicine.code == medicine)
            .order_by(InventoryBatch.expires_on)
        )
        return [b.id for b in rows]


def pair_totals(db: Database, facility: str, medicine: str) -> tuple[int, int]:
    """(on_hand, reserved) summed over every batch of one pair."""
    with db.session() as session:
        row = session.execute(
            text(
                "SELECT COALESCE(SUM(b.on_hand_quantity), 0), "
                "COALESCE(SUM(b.reserved_quantity), 0) "
                "FROM inventory_batches b JOIN facilities f ON f.id = b.facility_id "
                "JOIN medicines m ON m.id = b.medicine_id "
                "WHERE f.code = :f AND m.code = :m"
            ),
            {"f": facility, "m": medicine},
        ).one()
        return int(row[0]), int(row[1])


def assert_invariants(db: Database) -> None:
    """I2 (ledger) and T8 (reservations) hold for every batch."""
    with db.session() as session:
        ledger = session.execute(
            text(
                "SELECT b.id FROM inventory_batches b "
                "LEFT JOIN inventory_movements m ON m.inventory_batch_id = b.id "
                "GROUP BY b.id, b.on_hand_quantity "
                "HAVING b.on_hand_quantity <> COALESCE(SUM(m.quantity_delta), 0)"
            )
        ).all()
        assert ledger == [], "I2 violated"
        reserved = session.execute(
            text(
                "SELECT b.id FROM inventory_batches b "
                "LEFT JOIN stock_reservations r ON r.inventory_batch_id = b.id "
                "AND r.status = 'active' "
                "GROUP BY b.id, b.reserved_quantity "
                "HAVING b.reserved_quantity <> COALESCE(SUM(r.quantity), 0)"
            )
        ).all()
        assert reserved == [], "T8 violated"


def transfer_id(client: TestClient, code: str) -> str:
    response = client.get("/api/v1/transfers?page_size=100")
    assert response.status_code == 200, response.text
    for item in response.json()["items"]:
        if item["proposal_code"] == code:
            return str(item["id"])
    raise AssertionError(f"transfer {code} not found")


def s1_body(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> tuple[Json, int]:
    """S1 proposal body (DH02 -> NV-CHC04, amoxicillin) built from the engine's candidate."""
    response = client.get(
        f"/api/v1/redistribution/options?recipient_facility_id={fid['NV-CHC04']}"
        f"&medicine_id={mid['AMX-500-CAP']}"
    )
    assert response.status_code == 200, response.text
    candidate = next(c for c in response.json()["candidates"] if c["donor"]["code"] == "NV-DH02")
    assert candidate["status"] == "feasible"
    items = [
        {"inventory_batch_id": b["batch_id"], "quantity": b["quantity"]}
        for b in candidate["batches"]
    ]
    body: Json = {
        "donor_facility_id": str(fid["NV-DH02"]),
        "recipient_facility_id": str(fid["NV-CHC04"]),
        "medicine_id": str(mid["AMX-500-CAP"]),
        "items": items,
        "notes": "pytest",
    }
    return body, int(candidate["transfer_quantity"])


def create_s1(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> tuple[Json, int]:
    body, quantity = s1_body(client, fid, mid)
    response = client.post("/api/v1/transfers", json=body)
    assert response.status_code == 201, response.text
    detail: Json = response.json()
    return detail, quantity
