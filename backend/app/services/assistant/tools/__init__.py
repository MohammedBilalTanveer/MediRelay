"""Compatibility exports for the assistant tool registry and shared types."""

from app.services.assistant.tool_support import medicine_label
from app.services.assistant.tools.registry import (
    TOOLS,
    ToolSpec,
    execute_tool,
    tool_definitions,
)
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
