"""POST /api/v1/redistribution/optimise against the seeded database (DOMAIN_RULES section 11)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
from app.models import AuditLog, Facility, Medicine, TransferProposal
from app.seed.loader import load_seed
from tests.integration.conftest import alembic_config, authenticated_test_client

D = date(2026, 12, 7)
Json = dict[str, Any]
CODES = ["A_SINGLE_DONOR", "B_MULTI_DONOR", "C_TRANSFER_PLUS_PROCUREMENT", "D_PROCUREMENT_ONLY"]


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


def counts(db: Database) -> tuple[int, int]:
    with db.session() as session:
        return (
            session.scalar(select(func.count()).select_from(TransferProposal)) or 0,
            session.scalar(select(func.count()).select_from(AuditLog)) or 0,
        )


def optimise(client: TestClient, body: Json) -> Json:
    response = client.post("/api/v1/redistribution/optimise", json=body)
    assert response.status_code == 200, response.text
    result: Json = response.json()
    return result


def test_seeded_critical_pair_returns_four_ordered_consistent_plans(
    client: TestClient,
    seeded: Database,
    fid: dict[str, uuid.UUID],
    mid: dict[str, uuid.UUID],
) -> None:
    before = counts(seeded)
    body = optimise(
        client,
        {"recipient_facility_id": str(fid["NV-CHC04"]), "medicine_id": str(mid["AMX-500-CAP"])},
    )
    assert counts(seeded) == before  # read-only: no proposals, no audit rows

    meta = body["meta"]
    assert meta["as_of"] == "2026-12-07"
    assert meta["algorithm_version"] == "strategy-baseline-1.0.0"
    assert meta["assumptions"] and meta["limitations"]
    assert body["solver"] == {"type": "deterministic_baseline", "status": "completed"}
    recipient = body["recipient"]
    assert recipient["facility"]["code"] == "NV-CHC04"
    assert recipient["recipient_gap"] == 1650 and recipient["horizon_days"] == 30

    plans = body["plans"]
    assert [p["code"] for p in plans] == CODES
    by_code = {p["code"]: p for p in plans}
    assert body["recommended_plan_code"] in CODES
    assert by_code[body["recommended_plan_code"]]["feasible"] is True
    for p in plans:
        assert "optimal" not in p["label"].lower()

    for p in plans:
        assert p["total_transfer_units"] == sum(t["quantity"] for t in p["transfers"])
        assert p["donors_used"] == len(p["transfers"])
        assert len({t["donor"]["code"] for t in p["transfers"]}) == p["donors_used"]
        assert 0 <= p["projected_unmet_units_after"] <= recipient["recipient_gap"]
        for t in p["transfers"]:
            assert t["quantity"] == sum(b["quantity"] for b in t["batches"]) > 0
        if p["transfers"]:
            assert p["latest_arrival_date"] == max(
                t["estimated_arrival_date"] for t in p["transfers"]
            )
        else:
            assert p["latest_arrival_date"] is None
        if p["code"] in ("A_SINGLE_DONOR", "B_MULTI_DONOR"):
            assert p["procurement"] is None
        if not p["feasible"]:
            assert p["reason_codes"] and p["total_transfer_units"] == 0

    a, b, c, d = (by_code[code] for code in CODES)
    assert a["donors_used"] <= 1
    assert b["total_transfer_units"] >= a["total_transfer_units"]
    assert b["projected_unmet_units_after"] <= a["projected_unmet_units_after"]
    assert c["transfers"] == b["transfers"]
    assert d["transfers"] == [] and d["feasible"] is True
    assert d["procurement"] is not None and d["procurement"]["raw_quantity"] > 0
    assert d["procurement"]["suggested_quantity"] >= d["procurement"]["raw_quantity"]
    assert d["procurement"]["estimated_arrival_date"] == "2026-12-21"  # lead time 14
    if c["procurement"] is not None:
        assert c["procurement"]["raw_quantity"] <= d["procurement"]["raw_quantity"]


def test_horizon_is_respected(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    body = optimise(
        client,
        {
            "recipient_facility_id": str(fid["NV-CHC04"]),
            "medicine_id": str(mid["AMX-500-CAP"]),
            "horizon_days": 7,
        },
    )
    assert body["recipient"]["horizon_days"] == 7
    assert body["recipient"]["recipient_gap"] == 270
    assert [p["code"] for p in body["plans"]] == CODES


def test_unknown_ids_are_404_and_bad_horizon_is_422(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    url = "/api/v1/redistribution/optimise"
    good = {"recipient_facility_id": str(fid["NV-CHC04"]), "medicine_id": str(mid["AMX-500-CAP"])}
    for patch in ({"medicine_id": str(uuid.uuid4())}, {"recipient_facility_id": str(uuid.uuid4())}):
        missing = client.post(url, json={**good, **patch})
        assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"
    for horizon in (6, 91):
        bad = client.post(url, json={**good, "horizon_days": horizon})
        assert bad.status_code == 422 and bad.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.post(url, json={"medicine_id": good["medicine_id"]}).status_code == 422
