"""Stockout-risk listing tool."""

from __future__ import annotations

from app.services.assistant.tool_support import (
    date_string,
    forecast_links,
    link,
    require_facility,
    require_medicine,
    risk_evidence,
    risk_item,
    risk_rows,
)
from app.services.assistant.types import StockoutRisksInput, ToolContext, ToolResult
from app.services.forecasting import risk_counts
from app.services.refs import load_refs


def stockout_risks(ctx: ToolContext, inp: StockoutRisksInput) -> ToolResult:
    require_facility(ctx.session, inp.facility_id, ctx.facility_ids)
    require_medicine(ctx.session, inp.medicine_id)
    rows = risk_rows(ctx, inp.facility_id, inp.medicine_id, load_refs(ctx.session))
    counts = risk_counts(row.risk_level for row in rows)
    if inp.risk_level is not None:
        rows = [row for row in rows if row.risk_level is inp.risk_level]
    items = rows[: inp.limit]
    output = {
        "as_of": date_string(ctx.as_of),
        "total": len(rows),
        "returned": len(items),
        "stockout_risk_counts": counts.model_dump(),
        "items": [risk_item(row) for row in items],
    }
    return ToolResult(
        output,
        f"{len(rows)} matching pairs; {len(items)} returned.",
        risk_evidence(items, ctx.as_of),
        [link("Stockout risks", "/forecasts"), *forecast_links(items)],
    )
