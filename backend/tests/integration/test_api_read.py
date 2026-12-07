"""M3: auth, RBAC/facility scope and read APIs against the seeded PostgreSQL test database."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings
from app.db.session import Database
from app.main import create_app
from app.models import Facility, InventoryBatch
from app.seed.loader import load_seed
from tests.integration.conftest import alembic_config

D = date(2026, 12, 7)
PASSWORD = "integration-demo-password"
COORDINATOR = "coordinator@medirelay.test"
PHARMACIST = "pharmacist.riverside@medirelay.test"  # NV-CHC04


@pytest.fixture(scope="module")
def seeded(test_database_url: str) -> Iterator[Database]:
    command.upgrade(alembic_config(test_database_url), "head")
    db = Database(test_database_url)
    with db.session() as session:
        load_seed(session, D, PASSWORD)
    yield db
    db.dispose()


@pytest.fixture
def client(seeded: Database, test_database_url: str) -> TestClient:
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None,
        app_env="test",
        demo_mode=True,
        app_business_date=D,
        database_url=test_database_url,
        cors_origins=["http://localhost:5173"],
        jwt_secret_key="t" * 40,
    )
    return TestClient(create_app(settings, database=seeded), raise_server_exceptions=False)


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def ids(seeded: Database) -> dict[str, uuid.UUID]:
    with seeded.session() as session:
        return {f.code: f.id for f in session.scalars(select(Facility))}


# --- auth -----------------------------------------------------------------------------------


def test_login_returns_token_and_user(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"email": "Coordinator@MediRelay.test", "password": PASSWORD}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "regional_coordinator"
    assert body["user"]["facility"] is None
    assert "transfer:create" in body["user"]["permissions"]
    assert "password" not in response.text


def test_unknown_email_and_wrong_password_look_identical(client: TestClient) -> None:
    wrong = client.post("/api/v1/auth/login", json={"email": COORDINATOR, "password": "nope"})
    unknown = client.post(
        "/api/v1/auth/login", json={"email": "ghost@medirelay.test", "password": "nope"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_login_rate_limited_after_five_failures(client: TestClient) -> None:
    for _ in range(5):
        response = client.post("/api/v1/auth/login", json={"email": PHARMACIST, "password": "x"})
        assert response.status_code == 401
    blocked = client.post("/api/v1/auth/login", json={"email": PHARMACIST, "password": PASSWORD})
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"


def test_me_requires_valid_token(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401
    bad = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer junk"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "UNAUTHENTICATED"
    me = client.get("/api/v1/auth/me", headers=_login(client, PHARMACIST))
    assert me.status_code == 200
    assert me.json()["facility"]["code"] == "NV-CHC04"
    assert "audit:read" not in me.json()["permissions"]


@pytest.mark.parametrize(
    "path",
    ["/api/v1/facilities", "/api/v1/medicines", "/api/v1/inventory"],
)
def test_read_endpoints_require_auth(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 401


# --- facilities -----------------------------------------------------------------------------


def test_facility_list_with_risk_counts(client: TestClient) -> None:
    response = client.get("/api/v1/facilities?page_size=100", headers=_login(client, COORDINATOR))
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == len(body["items"]) >= 2
    first = body["items"][0]
    assert first["location_is_synthetic"] is True
    total_pairs = sum(sum(f["risk_counts"].values()) for f in body["items"] if f["risk_counts"])
    assert total_pairs == 132  # pinned in test_seed_scenarios
    criticals = sum(f["risk_counts"]["critical"] for f in body["items"] if f["risk_counts"])
    assert criticals == 11


def test_facility_list_pagination_and_validation(client: TestClient) -> None:
    headers = _login(client, COORDINATOR)
    page = client.get("/api/v1/facilities?page=2&page_size=2", headers=headers).json()
    assert page["page"] == 2 and page["page_size"] == 2 and len(page["items"]) <= 2
    bad = client.get("/api/v1/facilities?page_size=101", headers=headers)
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "VALIDATION_ERROR"


def test_pharmacist_sees_only_own_facility(client: TestClient, ids: dict[str, uuid.UUID]) -> None:
    headers = _login(client, PHARMACIST)
    body = client.get("/api/v1/facilities", headers=headers).json()
    assert [f["code"] for f in body["items"]] == ["NV-CHC04"]
    own = client.get(f"/api/v1/facilities/{ids['NV-CHC04']}", headers=headers)
    assert own.status_code == 200
    other = client.get(f"/api/v1/facilities/{ids['NV-DH02']}", headers=headers)
    assert other.status_code == 403
    assert other.json()["error"]["code"] == "FACILITY_SCOPE_VIOLATION"


def test_unknown_facility_is_404(client: TestClient) -> None:
    response = client.get(f"/api/v1/facilities/{uuid.uuid4()}", headers=_login(client, COORDINATOR))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_inventory_summary_is_per_medicine(client: TestClient, ids: dict[str, uuid.UUID]) -> None:
    response = client.get(
        f"/api/v1/facilities/{ids['NV-CHC04']}/inventory-summary",
        headers=_login(client, COORDINATOR),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["meta"]["as_of"] == "2026-12-07"
    assert body["meta"]["algorithm_version"] == "forecast-baseline-1.0.0"
    assert body["meta"]["limitations"]
    codes = [item["medicine"]["code"] for item in body["items"]]
    assert codes == sorted(codes) and len(codes) == len(set(codes))
    for item in body["items"]:
        assert item["usable_available_quantity"] == (
            item["usable_quantity"] - item["reserved_quantity"]
        )
        assert item["on_hand_total"] == (
            item["usable_quantity"] + item["blocked_quantity"] + item["expired_quantity"]
        )


# --- medicines and inventory ----------------------------------------------------------------


def test_medicines_list_and_detail(client: TestClient) -> None:
    headers = _login(client, PHARMACIST)
    body = client.get("/api/v1/medicines?page_size=100", headers=headers).json()
    assert body["total"] == len(body["items"]) > 0
    one = client.get(f"/api/v1/medicines/{body['items'][0]['id']}", headers=headers)
    assert one.status_code == 200
    assert client.get(f"/api/v1/medicines/{uuid.uuid4()}", headers=headers).status_code == 404


def test_inventory_list_filters_and_sort(client: TestClient, ids: dict[str, uuid.UUID]) -> None:
    headers = _login(client, COORDINATOR)
    body = client.get(
        f"/api/v1/inventory?facility_id={ids['NV-DH02']}&sort=-expires_on&page_size=100",
        headers=headers,
    ).json()
    assert body["items"] and all(r["facility"]["code"] == "NV-DH02" for r in body["items"])
    dates = [r["expires_on"] for r in body["items"]]
    assert dates == sorted(dates, reverse=True)
    for row in body["items"]:
        assert row["is_expired"] == (row["expires_on"] <= "2026-12-07")
        assert row["available_quantity"] == max(
            row["on_hand_quantity"] - row["reserved_quantity"], 0
        )

    expiring = client.get("/api/v1/inventory?expiring_within_days=30", headers=headers).json()
    assert all(r["days_to_expiry"] <= 30 for r in expiring["items"])
    wildcard = client.get("/api/v1/inventory?search=%25", headers=headers).json()
    assert wildcard["total"] == 0  # LIKE wildcards are escaped
    assert client.get("/api/v1/inventory?sort=bogus", headers=headers).status_code == 422


def test_inventory_scope_for_pharmacist(client: TestClient, ids: dict[str, uuid.UUID]) -> None:
    headers = _login(client, PHARMACIST)
    body = client.get("/api/v1/inventory?page_size=100", headers=headers).json()
    assert body["total"] > 0
    assert {r["facility"]["code"] for r in body["items"]} == {"NV-CHC04"}
    denied = client.get(f"/api/v1/inventory?facility_id={ids['NV-DH02']}", headers=headers)
    assert denied.status_code == 403


def test_batch_detail_and_scope(client: TestClient, seeded: Database) -> None:
    with seeded.session() as session:
        batches = {
            code: batch_id
            for batch_id, code in session.execute(
                select(InventoryBatch.id, Facility.code).join(
                    Facility, Facility.id == InventoryBatch.facility_id
                )
            )
        }
    coordinator = _login(client, COORDINATOR)
    detail = client.get(f"/api/v1/inventory/batches/{batches['NV-DH02']}", headers=coordinator)
    assert detail.status_code == 200
    body = detail.json()
    assert isinstance(body["reservations"], list)
    assert len(body["movements"]) <= 50
    pharmacist = _login(client, PHARMACIST)
    denied = client.get(f"/api/v1/inventory/batches/{batches['NV-DH02']}", headers=pharmacist)
    assert denied.status_code == 403
    missing = client.get(f"/api/v1/inventory/batches/{uuid.uuid4()}", headers=coordinator)
    assert missing.status_code == 404
