"""Read-only procurement recommendation tool."""

from __future__ import annotations

from collections import Counter

from app.schemas.assistant import AssistantEvidence
from app.services.assistant.tool_support import (
    evidence,
    link,
    procurement_item,
    require_facility,
    require_medicine,
)
from app.services.assistant.types import (
    MAX_EVIDENCE_ITEMS,
    ProcurementInput,
    ToolContext,
    ToolResult,
)
from app.services.procurement import procurement_rows
from app.services.refs import load_refs


def procurement_plan(ctx: ToolContext, inp: ProcurementInput) -> ToolResult:
    require_facility(ctx.session, inp.facility_id, ctx.facility_ids)
    require_medicine(ctx.session, inp.medicine_id)
    rows, _ = procurement_rows(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        *load_refs(ctx.session),
        facility_ids=(
            [inp.facility_id]
            if inp.facility_id is not None
            else list(ctx.facility_ids)
            if ctx.facility_ids is not None
            else None
        ),
        medicine_ids=[inp.medicine_id] if inp.medicine_id else None,
    )
    statuses = Counter(row.recommendation_status.value for row in rows)
    items = rows[: inp.limit]
    output = {
        "as_of": ctx.as_of.isoformat(),
        "total": len(rows),
        "returned": len(items),
        "status_counts": dict(statuses),
        "items": [procurement_item(row) for row in items],
    }
    evidence_items: list[AssistantEvidence] = []
    for row in items[:MAX_EVIDENCE_ITEMS]:
        where = f"{row.medicine.name} at {row.facility.name}"
        evidence_items.append(
            evidence(
                f"Recommendation status: {where}",
                row.recommendation_status.value,
                "procurement_recommendation",
                row.facility.id,
                ctx.as_of,
            )
        )
        if row.suggested_order_quantity is not None:
            evidence_items.append(
                evidence(
                    f"Suggested order quantity ({row.medicine.base_unit}): {where}",
                    row.suggested_order_quantity,
                    "procurement_recommendation",
                    row.facility.id,
                    ctx.as_of,
                )
            )
    return ToolResult(
        output,
        f"{len(rows)} pairs assessed; {len(items)} returned.",
        evidence_items,
        [link("Procurement recommendations", "/procurement")],
    )
