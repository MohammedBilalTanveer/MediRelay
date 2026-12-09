"""Facility inventory detail tool."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.algorithms.enums import BatchStatus
from app.algorithms.forecasting import risk_sort_key
from app.algorithms.inventory import is_usable
from app.algorithms.types import BatchState
from app.models import InventoryBatch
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
    MAX_ROWS,
    FacilityInventoryInput,
    ToolContext,
    ToolResult,
)
from app.services.forecasting import forecast_pairs
from app.services.refs import load_refs


def facility_inventory(ctx: ToolContext, inp: FacilityInventoryInput) -> ToolResult:
    require_facility(ctx.session, inp.facility_id, ctx.facility_ids)
    require_medicine(ctx.session, inp.medicine_id)
    facilities, medicines = load_refs(ctx.session)
    forecasts = forecast_pairs(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        facility_ids=[inp.facility_id],
        medicine_ids=[inp.medicine_id] if inp.medicine_id else None,
    )
    ranked = sorted(
        forecasts.items(),
        key=lambda kv: risk_sort_key(
            kv[1][1].risk_level, kv[1][1].days_until_stockout, "", medicines[kv[0][1]].code
        ),
    )[:MAX_ROWS]
    facility = facilities[inp.facility_id]
    pairs: list[dict[str, Any]] = []
    evidence_items: list[AssistantEvidence] = []
    for (_, mid), (_, forecast) in ranked:
        medicine = medicines[mid]
        quantities = forecast.quantities
        pairs.append(
            {
                "medicine": medicine_label(medicine),
                "medicine_id": str(mid),
                "unit": medicine.base_unit,
                "on_hand_total": quantities.on_hand_total,
                "usable_available_quantity": quantities.usable_available_quantity,
                "reserved_quantity": quantities.reserved_quantity,
                "blocked_quantity": quantities.blocked_quantity,
                "expired_quantity": quantities.expired_quantity,
                "risk_level": forecast.risk_level.value,
            }
        )
        if len(evidence_items) < MAX_EVIDENCE_ITEMS:
            evidence_items.append(
                evidence(
                    f"Usable available ({medicine.base_unit}): {medicine.name} at {facility.name}",
                    quantities.usable_available_quantity,
                    "inventory_pair",
                    inp.facility_id,
                    ctx.as_of,
                )
            )
    batches: list[dict[str, Any]] = []
    if inp.medicine_id is not None:
        rows = ctx.session.scalars(
            select(InventoryBatch)
            .where(
                InventoryBatch.facility_id == inp.facility_id,
                InventoryBatch.medicine_id == inp.medicine_id,
            )
            .order_by(InventoryBatch.expires_on, InventoryBatch.batch_number)
            .limit(MAX_ROWS)
        )
        for batch in rows:
            state = BatchState(
                batch_id=str(batch.id),
                batch_number=batch.batch_number,
                expires_on=batch.expires_on,
                on_hand=batch.on_hand_quantity,
                reserved=batch.reserved_quantity,
                status=BatchStatus(batch.status),
                manufactured_on=batch.manufactured_on,
            )
            batches.append(
                {
                    "batch_id": str(batch.id),
                    "batch_number": batch.batch_number,
                    "expires_on": date_string(batch.expires_on),
                    "days_to_expiry": (batch.expires_on - ctx.as_of).days,
                    "on_hand_quantity": batch.on_hand_quantity,
                    "reserved_quantity": batch.reserved_quantity,
                    "available_quantity": state.available,
                    "status": state.status.value,
                    "is_usable": is_usable(state, ctx.as_of),
                }
            )
    output = {
        "as_of": date_string(ctx.as_of),
        "facility": facility.name,
        "facility_id": str(inp.facility_id),
        "pairs": pairs,
        "batches": batches,
    }
    return ToolResult(
        output,
        f"{len(pairs)} medicines at {facility.name}; {len(batches)} batches listed.",
        evidence_items,
        [link(facility.name, f"/facilities/{inp.facility_id}"), link("Inventory", "/inventory")],
    )
