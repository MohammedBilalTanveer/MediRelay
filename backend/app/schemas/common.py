"""Shared API schemas (API_CONTRACT §1.1, §3.1). Mirrored in frontend/src/types/api.ts."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.algorithms.enums import ScenarioEventType


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ErrorDetail(ApiModel):
    code: str
    message: str
    details: dict[str, Any]


class ErrorResponse(ApiModel):
    error: ErrorDetail


class HealthResponse(ApiModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]


class MetaResponse(ApiModel):
    app_name: Literal["MediRelay Sentinel"]
    version: str
    demo_mode: bool
    app_mode: Literal["demo", "live", "readonly"]
    app_data_mode: Literal["synthetic", "live"]
    demo_actions_enabled: bool
    business_date: date
    business_date_fixed: bool
    ai_provider_status: Literal["available", "not_configured"]
    supported_scenario_types: list[ScenarioEventType]
    algorithm_versions: dict[str, str]
    data_notice: str
