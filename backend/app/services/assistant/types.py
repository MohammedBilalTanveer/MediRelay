"""Shared assistant tool context, input contracts, and result types."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.algorithms.enums import StockoutRiskLevel
from app.algorithms.types import Policy
from app.core.clock import Clock
from app.schemas.assistant import AssistantEvidence, AssistantLink

MAX_ROWS = 10
MAX_EVIDENCE_ITEMS = 5


class ToolError(Exception):
    """Expected, client-safe tool failure (unknown id, invalid scenario...)."""


@dataclass(frozen=True, slots=True)
class ToolContext:
    session: Session
    as_of: date
    policy: Policy
    clock: Clock
    facility_ids: frozenset[uuid.UUID] | None = None


@dataclass(slots=True)
class ToolResult:
    output: dict[str, Any]
    summary: str
    evidence: list[AssistantEvidence] = field(default_factory=list)
    links: list[AssistantLink] = field(default_factory=list)
    is_error: bool = False


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class NetworkSummaryInput(ToolInput):
    facility_id: uuid.UUID | None = None


class StockoutRisksInput(ToolInput):
    facility_id: uuid.UUID | None = None
    medicine_id: uuid.UUID | None = None
    risk_level: StockoutRiskLevel | None = None
    limit: int = Field(default=MAX_ROWS, ge=1, le=MAX_ROWS)


class FacilityInventoryInput(ToolInput):
    facility_id: uuid.UUID
    medicine_id: uuid.UUID | None = None


class ExpiryRisksInput(ToolInput):
    facility_id: uuid.UUID | None = None
    medicine_id: uuid.UUID | None = None
    window_days: int = 90
    limit: int = Field(default=MAX_ROWS, ge=1, le=MAX_ROWS)


class RedistributionInput(ToolInput):
    recipient_facility_id: uuid.UUID
    medicine_id: uuid.UUID
    horizon_days: int | None = Field(default=None, ge=7, le=90)


class StrategyInput(ToolInput):
    recipient_facility_id: uuid.UUID
    medicine_id: uuid.UUID
    horizon_days: int = Field(default=30, ge=7, le=90)


class ProcurementInput(ToolInput):
    facility_id: uuid.UUID | None = None
    medicine_id: uuid.UUID | None = None
    limit: int = Field(default=MAX_ROWS, ge=1, le=MAX_ROWS)


class ScenarioInput(ToolInput):
    scenario_type: Literal[
        "demand_surge", "supplier_delay", "facility_outage", "batch_recall", "route_disruption"
    ]
    facility_id: uuid.UUID | None = None
    medicine_id: uuid.UUID | None = None
    multiplier: float | None = None
    shipment_id: uuid.UUID | None = None
    delay_days: int | None = None
    batch_id: uuid.UUID | None = None
    route_id: uuid.UUID | None = None
    mode: Literal["unavailable", "delay"] | None = None
    extra_days: int | None = None
    horizon_days: int = 30


class ExplainInput(ToolInput):
    facility_id: uuid.UUID
    medicine_id: uuid.UUID
