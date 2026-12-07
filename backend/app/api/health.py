"""`GET /health` — readiness without leaking configuration (API_CONTRACT §3.1)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.db.session import Database, get_database
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse, "description": "Database unavailable"}},
)
def health(database: Annotated[Database, Depends(get_database)]) -> JSONResponse:
    if database.ping():
        body = HealthResponse(status="ok", database="ok")
        return JSONResponse(body.model_dump(), status_code=200)
    body = HealthResponse(status="degraded", database="unavailable")
    return JSONResponse(body.model_dump(), status_code=503)
