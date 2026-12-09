"""Read-only assistant tool registry and dispatcher (D-056).

No tool writes anything: no transfer/procurement workflow call, no ledger change, no audit row.
Every output is bounded (top N rows), JSON-serialisable and built only from service results.
Units are never summed across different medicines.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypeGuard

from pydantic import ValidationError

from app.algorithms.enums import StockoutRiskLevel
from app.algorithms.expiry import ALLOWED_WINDOWS
from app.core.errors import AppError
from app.schemas.assistant import AssistantTool
from app.services.assistant.tool_support import (
    medicine_label,
)
from app.services.assistant.tools.expiry import expiry_risks as _expiry_risks
from app.services.assistant.tools.explain import explain_pair as _explain
from app.services.assistant.tools.forecasting import stockout_risks as _stockout_risks
from app.services.assistant.tools.inventory import facility_inventory as _facility_inventory
from app.services.assistant.tools.network import network_summary as _network_summary
from app.services.assistant.tools.procurement import procurement_plan as _procurement
from app.services.assistant.tools.redistribution import (
    compare_strategies as _strategies,
)
from app.services.assistant.tools.redistribution import (
    find_redistribution_options as _redistribution,
)
from app.services.assistant.tools.scenarios import run_scenario as _scenario
from app.services.assistant.types import (
    MAX_EVIDENCE_ITEMS,
    MAX_ROWS,
    ExpiryRisksInput,
    ExplainInput,
    FacilityInventoryInput,
    NetworkSummaryInput,
    ProcurementInput,
    RedistributionInput,
    ScenarioInput,
    StockoutRisksInput,
    StrategyInput,
    ToolContext,
    ToolError,
    ToolInput,
    ToolResult,
)

logger = logging.getLogger("medirelay.assistant")

__all__ = [
    "MAX_EVIDENCE_ITEMS",
    "MAX_ROWS",
    "TOOLS",
    "ExpiryRisksInput",
    "ExplainInput",
    "FacilityInventoryInput",
    "NetworkSummaryInput",
    "ProcurementInput",
    "RedistributionInput",
    "ScenarioInput",
    "StockoutRisksInput",
    "StrategyInput",
    "ToolContext",
    "ToolError",
    "ToolInput",
    "ToolResult",
    "ToolSpec",
    "execute_tool",
    "medicine_label",
    "tool_definitions",
]
# --- tools -------------------------------------------------------------------------------


# --- registry ----------------------------------------------------------------------------


def _schema(props: dict[str, dict[str, Any]], required: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": props,
        "required": required,
        "additionalProperties": False,
    }


_UUID = "string"
_FAC = {
    "type": _UUID,
    "description": "Facility UUID taken from the context or a prior tool result.",
}
_MED = {
    "type": _UUID,
    "description": "Medicine UUID taken from the context or a prior tool result.",
}
_LIMIT = {"type": "integer", "description": "Maximum rows to return (1-10)."}


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    model: type[ToolInput]
    schema: dict[str, Any]
    handler: Callable[[ToolContext, Any], ToolResult]


TOOLS: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in (
        ToolSpec(
            "get_network_summary",
            "Network-wide (or one facility) counts of stockout risk by level and expiry-risk "
            "batches, plus the top critical/high pairs. Read-only.",
            NetworkSummaryInput,
            _schema({"facility_id": _FAC}, []),
            _network_summary,
        ),
        ToolSpec(
            "get_stockout_risks",
            "List facility-medicine pairs by stockout risk (critical first) with usable stock, "
            "days of cover and projected stockout date. Read-only.",
            StockoutRisksInput,
            _schema(
                {
                    "facility_id": _FAC,
                    "medicine_id": _MED,
                    "risk_level": {
                        "type": "string",
                        "enum": [lv.value for lv in StockoutRiskLevel],
                    },
                    "limit": _LIMIT,
                },
                [],
            ),
            _stockout_risks,
        ),
        ToolSpec(
            "get_facility_inventory",
            "Usable, reserved, blocked and expired quantities per medicine at one facility, and "
            "batch detail when a medicine is given. Read-only.",
            FacilityInventoryInput,
            _schema({"facility_id": _FAC, "medicine_id": _MED}, ["facility_id"]),
            _facility_inventory,
        ),
        ToolSpec(
            "get_expiry_risks",
            "Batches ordered by projected expiry residual risk, within a window of 7, 30, 60 or "
            "90 days. Read-only.",
            ExpiryRisksInput,
            _schema(
                {
                    "facility_id": _FAC,
                    "medicine_id": _MED,
                    "window_days": {"type": "integer", "enum": list(ALLOWED_WINDOWS)},
                    "limit": _LIMIT,
                },
                [],
            ),
            _expiry_risks,
        ),
        ToolSpec(
            "find_redistribution_options",
            "Donor facilities that could transfer a medicine to a recipient, with feasible "
            "quantities and arrival dates. Never creates a proposal.",
            RedistributionInput,
            _schema(
                {
                    "recipient_facility_id": _FAC,
                    "medicine_id": _MED,
                    "horizon_days": {"type": "integer", "description": "Planning horizon 7-90."},
                },
                ["recipient_facility_id", "medicine_id"],
            ),
            _redistribution,
        ),
        ToolSpec(
            "compare_supply_strategies",
            "Compare deterministic supply plans (transfer, procurement, combined) for a "
            "recipient and medicine. Read-only; creates nothing.",
            StrategyInput,
            _schema(
                {
                    "recipient_facility_id": _FAC,
                    "medicine_id": _MED,
                    "horizon_days": {"type": "integer", "description": "Planning horizon 7-90."},
                },
                ["recipient_facility_id", "medicine_id"],
            ),
            _strategies,
        ),
        ToolSpec(
            "get_procurement_plan",
            "Procurement recommendations (order status, suggested quantity, supplier, arrival) "
            "for pairs in scope. Never creates an order.",
            ProcurementInput,
            _schema({"facility_id": _FAC, "medicine_id": _MED, "limit": _LIMIT}, []),
            _procurement,
        ),
        ToolSpec(
            "run_scenario_simulation",
            "Evaluate ONE what-if event on an in-memory snapshot (simulation only, nothing is "
            "saved). Provide scenario_type and the fields it needs: demand_surge needs "
            "facility_id, medicine_id, multiplier (1.1-5); facility_outage needs facility_id; "
            "supplier_delay needs shipment_id, delay_days; batch_recall needs batch_id; "
            "route_disruption needs route_id, mode and extra_days for delay.",
            ScenarioInput,
            _schema(
                {
                    "scenario_type": {
                        "type": "string",
                        "enum": [
                            "demand_surge",
                            "supplier_delay",
                            "facility_outage",
                            "batch_recall",
                            "route_disruption",
                        ],
                    },
                    "facility_id": _FAC,
                    "medicine_id": _MED,
                    "multiplier": {"type": "number"},
                    "shipment_id": {"type": _UUID},
                    "delay_days": {"type": "integer"},
                    "batch_id": {"type": _UUID},
                    "route_id": {"type": _UUID},
                    "mode": {"type": "string", "enum": ["unavailable", "delay"]},
                    "extra_days": {"type": "integer"},
                    "horizon_days": {"type": "integer", "description": "Horizon 7-90."},
                },
                ["scenario_type"],
            ),
            _scenario,
        ),
        ToolSpec(
            "explain_recommendation",
            "Deterministic explanation of the stockout forecast for a facility and medicine, "
            "plus the top redistribution candidate and the procurement suggestion. Read-only.",
            ExplainInput,
            _schema({"facility_id": _FAC, "medicine_id": _MED}, ["facility_id", "medicine_id"]),
            _explain,
        ),
    )
}


def tool_definitions() -> list[dict[str, Any]]:
    """Provider-facing tool definitions (strict, no additional properties)."""
    return [
        {
            "name": t.name,
            "description": t.description,
            "input_schema": t.schema,
            "strict": True,
        }
        for t in TOOLS.values()
    ]


def _error(message: str) -> ToolResult:
    return ToolResult({"error": message}, f"Error: {message}", is_error=True)


def is_assistant_tool(name: str) -> TypeGuard[AssistantTool]:
    return name in TOOLS


def execute_tool(ctx: ToolContext, name: str, raw_input: Any) -> ToolResult:
    """Run an allowlisted tool. Unknown names, bad input and failures become error results."""
    spec = TOOLS.get(name)
    if spec is None:
        return _error(f"Tool '{name}' is not available. This assistant is read-only.")
    if not isinstance(raw_input, dict):
        return _error("Tool input must be a JSON object.")
    try:
        parsed = spec.model.model_validate(raw_input)
    except ValidationError as exc:
        fields = sorted({".".join(str(p) for p in e["loc"]) or "input" for e in exc.errors()})
        return _error(f"Invalid input (fields: {', '.join(fields)}).")
    try:
        return spec.handler(ctx, parsed)
    except ToolError as exc:
        return _error(str(exc))
    except AppError as exc:
        return _error(exc.message)
    except Exception:  # a tool failure must never crash the chat
        logger.exception("assistant tool %s failed", name)
        return _error("The tool failed unexpectedly.")
