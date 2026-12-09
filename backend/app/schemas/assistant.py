"""AI Copilot shapes (API_CONTRACT 3.15). The assistant is read-only (D-056)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Literal

from pydantic import Field

from app.schemas.common import ApiModel
from app.schemas.refs import WarningItem

ProviderStatus = Literal["available", "not_configured", "error"]
AssistantTool = Literal[
    "get_network_summary",
    "get_stockout_risks",
    "get_facility_inventory",
    "get_expiry_risks",
    "find_redistribution_options",
    "compare_supply_strategies",
    "get_procurement_plan",
    "run_scenario_simulation",
    "explain_recommendation",
]
AssistantMode = Literal["llm", "fallback"]

MESSAGE_MAX_LENGTH = 1000


class AssistantContext(ApiModel):
    facility_id: uuid.UUID | None = None
    medicine_id: uuid.UUID | None = None


class AssistantChatRequest(ApiModel):
    message: str = Field(min_length=1, max_length=MESSAGE_MAX_LENGTH)
    context: AssistantContext | None = None


class AssistantStatus(ApiModel):
    provider_status: ProviderStatus
    suggested_prompts: list[str]


class AssistantToolCall(ApiModel):
    tool: AssistantTool
    input: dict[str, Any]
    output_summary: str


class AssistantEvidence(ApiModel):
    label: str
    value: str | int | float | None
    entity_type: str
    entity_id: uuid.UUID | None
    as_of: date


class AssistantLink(ApiModel):
    label: str
    path: str


class AssistantChatResponse(ApiModel):
    mode: AssistantMode
    provider_status: ProviderStatus
    answer: str
    intent: str | None
    tool_calls: list[AssistantToolCall]
    evidence: list[AssistantEvidence]
    links: list[AssistantLink]
    suggested_prompts: list[str]
    warnings: list[WarningItem]
