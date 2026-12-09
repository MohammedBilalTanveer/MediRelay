"""Network-level stockout and expiry summary tool."""

from __future__ import annotations

from app.algorithms.enums import ExpiryRiskLevel, StockoutRiskLevel
from app.services.assistant.tool_support import (
    date_string,
    evidence,
    forecast_links,
    link,
    require_facility,
    risk_evidence,
    risk_item,
    risk_rows,
)
from app.services.assistant.types import (
    MAX_EVIDENCE_ITEMS,
    NetworkSummaryInput,
    ToolContext,
    ToolResult,
)
from app.services.expiry import expiry_rows
from app.services.forecasting import risk_counts
from app.services.refs import load_refs


def network_summary(ctx: ToolContext, inp: NetworkSummaryInput) -> ToolResult:
    require_facility(ctx.session, inp.facility_id, ctx.facility_ids)
    refs = load_refs(ctx.session)
    scoped_facility_ids = (
        [inp.facility_id]
        if inp.facility_id is not None
        else list(ctx.facility_ids)
        if ctx.facility_ids is not None
        else None
    )
    rows = risk_rows(ctx, inp.facility_id, None, refs)
    counts = risk_counts(row.risk_level for row in rows)
    expiry, _ = expiry_rows(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        *refs,
        facility_ids=scoped_facility_ids,
    )
    at_risk = [
        row for row in expiry if row.risk_level in (ExpiryRiskLevel.HIGH, ExpiryRiskLevel.MEDIUM)
    ]
    top = [
        row
        for row in rows
        if row.risk_level in (StockoutRiskLevel.CRITICAL, StockoutRiskLevel.HIGH)
    ][:MAX_EVIDENCE_ITEMS]
    output = {
        "as_of": date_string(ctx.as_of),
        "scope": "facility" if inp.facility_id else "network",
        "facilities_monitored": (
            1
            if inp.facility_id is not None
            else len(ctx.facility_ids)
            if ctx.facility_ids is not None
            else len(refs[0])
        ),
        "pairs_evaluated": len(rows),
        "stockout_risk_counts": counts.model_dump(),
        "expiry_at_risk_batches": len(at_risk),
        "top_risks": [risk_item(row) for row in top],
        "note": "Counts are of facility-medicine pairs and batches; units are never summed "
        "across medicines.",
    }
    evidence_items = [
        evidence(
            f"Pairs at {level} stockout risk", getattr(counts, level), "network", None, ctx.as_of
        )
        for level in ("critical", "high", "medium")
    ]
    evidence_items.append(
        evidence("Batches at high or medium expiry risk", len(at_risk), "network", None, ctx.as_of)
    )
    evidence_items += risk_evidence(top, ctx.as_of)
    return ToolResult(
        output,
        f"{len(rows)} pairs evaluated; {counts.critical} critical, {counts.high} high.",
        evidence_items,
        [link("Overview", "/overview"), *forecast_links(top)],
    )
