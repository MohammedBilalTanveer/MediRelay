"""Expiry-risk detail tool."""

from __future__ import annotations

from collections import Counter

from app.algorithms.expiry import ALLOWED_WINDOWS
from app.schemas.assistant import AssistantEvidence
from app.services.assistant.tool_support import (
    date_string,
    evidence,
    link,
    medicine_label,
    require_facility,
    require_medicine,
)
from app.services.assistant.types import (
    MAX_EVIDENCE_ITEMS,
    ExpiryRisksInput,
    ToolContext,
    ToolError,
    ToolResult,
)
from app.services.expiry import expiry_rows
from app.services.refs import load_refs


def expiry_risks(ctx: ToolContext, inp: ExpiryRisksInput) -> ToolResult:
    if inp.window_days not in ALLOWED_WINDOWS:
        raise ToolError(f"window_days must be one of {', '.join(map(str, ALLOWED_WINDOWS))}.")
    require_facility(ctx.session, inp.facility_id, ctx.facility_ids)
    require_medicine(ctx.session, inp.medicine_id)
    rows, _ = expiry_rows(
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
        window_days=inp.window_days,
    )
    levels = Counter(row.risk_level.value if row.risk_level else "unassessed" for row in rows)
    items = rows[: inp.limit]
    output = {
        "as_of": date_string(ctx.as_of),
        "window_days": inp.window_days,
        "total": len(rows),
        "returned": len(items),
        "risk_counts": dict(levels),
        "items": [
            {
                "batch_id": str(row.batch_id),
                "batch_number": row.batch_number,
                "facility": row.facility.name,
                "facility_id": str(row.facility.id),
                "medicine": medicine_label(row.medicine),
                "medicine_id": str(row.medicine.id),
                "unit": row.medicine.base_unit,
                "expires_on": date_string(row.expires_on),
                "days_to_expiry": row.days_to_expiry,
                "available_quantity": row.available_quantity,
                "projected_residual_at_expiry": row.projected_residual_at_expiry,
                "assessment_status": row.assessment_status.value,
                "risk_level": row.risk_level.value if row.risk_level else None,
            }
            for row in items
        ],
    }
    evidence_items: list[AssistantEvidence] = [
        evidence(
            f"Batches in the {inp.window_days}-day expiry window",
            len(rows),
            "expiry_window",
            None,
            ctx.as_of,
        )
    ]
    for row in items[:MAX_EVIDENCE_ITEMS]:
        where = f"{row.medicine.name} batch {row.batch_number} at {row.facility.name}"
        evidence_items.append(
            evidence(
                f"Days to expiry: {where}",
                row.days_to_expiry,
                "inventory_batch",
                row.batch_id,
                ctx.as_of,
            )
        )
        if row.projected_residual_at_expiry is not None:
            evidence_items.append(
                evidence(
                    f"Projected residual at expiry ({row.medicine.base_unit}): {where}",
                    row.projected_residual_at_expiry,
                    "inventory_batch",
                    row.batch_id,
                    ctx.as_of,
                )
            )
    return ToolResult(
        output,
        f"{len(rows)} batches listed in the {inp.window_days}-day window; {len(items)} returned.",
        evidence_items,
        [link("Expiry risks", "/expiry")],
    )
