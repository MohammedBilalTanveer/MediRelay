"""GET /consumption/trend (API_CONTRACT §3.3a, D-058)."""

# ruff: noqa: F811, F401

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import Database
from tests.integration.workflow_support import D, client, fid, mid, seeded

URL = "/api/v1/consumption/trend"
MED = "PCM-500-TAB"


def _set_day(
    db: Database, facility: str, medicine: str, offset: int, qty: int | None, status: str
) -> None:
    """Replace one facility/medicine/day record (offset days before the business date)."""
    day = D - timedelta(days=offset)
    with db.session() as session:
        session.execute(
            text(
                "DELETE FROM consumption_records WHERE consumption_date = :d AND "
                "facility_id = (SELECT id FROM facilities WHERE code = :f) AND "
                "medicine_id = (SELECT id FROM medicines WHERE code = :m)"
            ),
            {"d": day, "f": facility, "m": medicine},
        )
        if status != "absent":
            session.execute(
                text(
                    "INSERT INTO consumption_records (id, facility_id, medicine_id, "
                    "consumption_date, quantity_consumed, data_status, source_type, created_at) "
                    "SELECT gen_random_uuid(), f.id, m.id, :d, :q, :s, 'seed', now() "
                    "FROM facilities f, medicines m WHERE f.code = :f AND m.code = :m"
                ),
                {"d": day, "f": facility, "m": medicine, "q": qty, "s": status},
            )
        session.commit()


def _codes(db: Database) -> list[str]:
    with db.session() as session:
        return [r[0] for r in session.execute(text("SELECT code FROM facilities ORDER BY code"))]


def _trend(client: TestClient, mid: dict[str, uuid.UUID], **params: object) -> dict[str, Any]:
    response = client.get(URL, params={"medicine_id": str(mid[MED]), **params})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_window_lengths_and_ordering(client: TestClient, mid: dict[str, uuid.UUID]) -> None:
    default = _trend(client, mid)
    assert default["window_days"] == 30 and len(default["points"]) == 30
    for window in (7, 30, 90):
        body = _trend(client, mid, window_days=window)
        dates = [p["date"] for p in body["points"]]
        assert len(dates) == window == body["window_days"]
        assert dates == sorted(set(dates))
        assert body["end_date"] == str(D - timedelta(days=1))  # last forecast history day
        assert body["start_date"] == str(D - timedelta(days=window))
        assert dates[0] == body["start_date"] and dates[-1] == body["end_date"]
        assert body["meta"]["algorithm_version"] == "consumption-trend-1.0.0"
        assert body["meta"]["as_of"] == str(D)
        assert body["medicine"]["code"] == MED and body["unit"] == body["medicine"]["base_unit"]


def test_missing_is_null_not_zero_and_sums_over_facilities(
    client: TestClient,
    seeded: Database,
    mid: dict[str, uuid.UUID],
) -> None:
    n = _trend(client, mid, window_days=7)["facilities_in_scope"]
    assert n >= 3
    # End day: one facility zero, one 'missing' row, one no row; others keep their seed rows.
    _set_day(seeded, "NV-RH01", MED, 1, 0, "observed")
    _set_day(seeded, "NV-DH02", MED, 1, None, "missing")
    _set_day(seeded, "NV-DH03", MED, 1, None, "absent")
    # Two days back: every facility missing -> null quantity
    for code in _codes(seeded):
        _set_day(seeded, code, MED, 2, None, "missing")
    body = _trend(client, mid, window_days=7)
    last, prev = body["points"][-1], body["points"][-2]
    assert prev["date"] == str(D - timedelta(days=2))
    assert prev["quantity"] is None and prev["facilities_reported"] == 0
    assert prev["facilities_missing"] == n
    assert last["facilities_missing"] >= 2
    assert last["facilities_reported"] + last["facilities_missing"] == n
    # Three days back: only one facility reports a zero -> 0 (reported), not null
    for code in _codes(seeded):
        _set_day(seeded, code, MED, 3, None, "absent")
    _set_day(seeded, "NV-RH01", MED, 3, 0, "observed")
    body = _trend(client, mid, window_days=7)
    day3 = body["points"][-3]
    assert day3["quantity"] == 0 and day3["facilities_reported"] == 1
    known = [p["quantity"] for p in body["points"] if p["quantity"] is not None]
    assert body["total_reported_quantity"] == sum(known)
    assert body["average_daily_quantity"] == round(sum(known) / len(known), 2)


def test_facility_and_region_scope(
    client: TestClient,
    seeded: Database,
    fid: dict[str, uuid.UUID],
    mid: dict[str, uuid.UUID],
) -> None:
    everything = _trend(client, mid, window_days=7)
    single = _trend(client, mid, window_days=7, facility_id=str(fid["NV-RH01"]))
    assert single["facilities_in_scope"] == 1
    assert everything["facilities_in_scope"] > 7  # all three regions
    for p in single["points"]:
        assert p["facilities_reported"] + p["facilities_missing"] == 1
    with seeded.session() as session:
        session.execute(text("UPDATE facilities SET region = 'Elsewhere' WHERE code = 'NV-RH01'"))
        session.commit()
    elsewhere = _trend(client, mid, window_days=7, region="Elsewhere")
    assert elsewhere["facilities_in_scope"] == 1
    assert [p["quantity"] for p in elsewhere["points"]] == [p["quantity"] for p in single["points"]]
    rest = _trend(client, mid, window_days=7, region="Northvale (synthetic)")
    assert rest["facilities_in_scope"] == 6  # 7 Northvale facilities minus the moved one
    nothing = _trend(client, mid, window_days=7, region="Nowhere")
    assert nothing["facilities_in_scope"] == 0
    assert all(p["quantity"] is None and p["facilities_missing"] == 0 for p in nothing["points"])
    assert nothing["average_daily_quantity"] is None and nothing["total_reported_quantity"] == 0


def test_errors_and_required_medicine(
    client: TestClient,
    mid: dict[str, uuid.UUID],
) -> None:
    missing = client.get(URL)
    assert missing.status_code == 422 and missing.json()["error"]["code"] == "VALIDATION_ERROR"
    unknown_med = client.get(URL, params={"medicine_id": str(uuid.uuid4())})
    assert unknown_med.status_code == 404 and unknown_med.json()["error"]["code"] == "NOT_FOUND"
    unknown_fac = client.get(
        URL, params={"medicine_id": str(mid[MED]), "facility_id": str(uuid.uuid4())}
    )
    assert unknown_fac.status_code == 404
    for bad in ("14", "0", "abc"):
        r = client.get(URL, params={"medicine_id": str(mid[MED]), "window_days": bad})
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_no_cross_medicine_sum(client: TestClient, mid: dict[str, uuid.UUID]) -> None:
    a = _trend(client, mid, window_days=7)
    other = client.get(URL, params={"medicine_id": str(mid["ORS-SACH"]), "window_days": 7}).json()
    assert other["medicine"]["code"] == "ORS-SACH" and a["medicine"]["code"] == MED
    assert [p["quantity"] for p in a["points"]] != [p["quantity"] for p in other["points"]]
