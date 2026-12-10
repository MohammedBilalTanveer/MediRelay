"""Shared paths and request helpers for the M7 workflow API tests."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi.testclient import TestClient

from tests.integration.workflow_support import Json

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
