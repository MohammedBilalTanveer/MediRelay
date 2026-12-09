"""Read-only redistribution and strategy tools."""

from __future__ import annotations

from app.algorithms.enums import CandidateStatus
from app.services import redistribution as redistribution_service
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
    RedistributionInput,
    StrategyInput,
    ToolContext,
    ToolResult,
)


def find_redistribution_options(ctx: ToolContext, inp: RedistributionInput) -> ToolResult:
    require_facility(ctx.session, inp.recipient_facility_id, ctx.facility_ids)
    require_medicine(ctx.session, inp.medicine_id)
    result = redistribution_service.redistribution_options(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        inp.recipient_facility_id,
        inp.medicine_id,
        inp.horizon_days,
        facility_ids=ctx.facility_ids,
    )
    recipient = result.recipient
    unit = recipient.medicine.base_unit
    candidates = result.candidates[:MAX_EVIDENCE_ITEMS]
    output = {
        "as_of": date_string(ctx.as_of),
        "recipient": recipient.facility.name,
        "recipient_id": str(recipient.facility.id),
        "medicine": medicine_label(recipient.medicine),
        "medicine_id": str(recipient.medicine.id),
        "unit": unit,
        "recipient_usable_available_quantity": recipient.usable_available_quantity,
        "recipient_projected_stockout_date": date_string(recipient.projected_stockout_date),
        "recipient_gap": recipient.recipient_gap,
        "horizon_days": recipient.horizon_days,
        "candidates_total": len(result.candidates),
        "feasible_candidates": sum(
            1 for candidate in result.candidates if candidate.status is CandidateStatus.FEASIBLE
        ),
        "candidates": [
            {
                "donor": candidate.donor.name,
                "donor_id": str(candidate.donor.id),
                "status": candidate.status.value,
                "transfer_quantity": candidate.transfer_quantity,
                "estimated_transport_days": candidate.estimated_transport_days,
                "estimated_arrival_date": date_string(candidate.estimated_arrival_date),
                "donor_surplus": candidate.donor_surplus,
                "units_rescued_from_expiry": candidate.units_rescued_from_expiry,
                "reason_codes": candidate.reason_codes,
            }
            for candidate in candidates
        ],
        "reason_codes": result.meta.reason_codes,
    }
    evidence_items = [
        evidence(
            f"Recipient gap ({unit}): {recipient.medicine.name} at {recipient.facility.name}",
            recipient.recipient_gap,
            "inventory_pair",
            recipient.facility.id,
            ctx.as_of,
        )
    ]
    for candidate in candidates:
        if candidate.status is CandidateStatus.FEASIBLE:
            evidence_items.append(
                evidence(
                    f"Proposed transfer quantity ({unit}) from {candidate.donor.name}",
                    candidate.transfer_quantity,
                    "facility",
                    candidate.donor.id,
                    ctx.as_of,
                )
            )
    return ToolResult(
        output,
        f"{output['feasible_candidates']} feasible donors of {len(result.candidates)} candidates.",
        evidence_items,
        [
            link("Redistribution options", "/redistribution"),
            link(
                f"Forecast: {recipient.medicine.name} at {recipient.facility.name}",
                f"/forecasts/{recipient.facility.id}/{recipient.medicine.id}",
            ),
        ],
    )


def compare_strategies(ctx: ToolContext, inp: StrategyInput) -> ToolResult:
    require_facility(ctx.session, inp.recipient_facility_id, ctx.facility_ids)
    require_medicine(ctx.session, inp.medicine_id)
    result = redistribution_service.strategy_comparison(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        inp.recipient_facility_id,
        inp.medicine_id,
        inp.horizon_days,
        facility_ids=ctx.facility_ids,
    )
    recipient = result.recipient
    plans = [
        {
            "code": plan.code.value,
            "label": plan.label,
            "feasible": plan.feasible,
            "total_transfer_units": plan.total_transfer_units,
            "donors_used": plan.donors_used,
            "latest_arrival_date": date_string(plan.latest_arrival_date),
            "procurement_suggested_quantity": (
                plan.procurement.suggested_quantity if plan.procurement else None
            ),
            "projected_unmet_units_after": plan.projected_unmet_units_after,
            "expiry_units_rescued": plan.expiry_units_rescued,
        }
        for plan in result.plans
    ]
    output = {
        "as_of": date_string(ctx.as_of),
        "recipient": recipient.facility.name,
        "medicine": medicine_label(recipient.medicine),
        "unit": recipient.medicine.base_unit,
        "recipient_gap": recipient.recipient_gap,
        "horizon_days": inp.horizon_days,
        "recommended_plan_code": (
            result.recommended_plan_code.value if result.recommended_plan_code else None
        ),
        "solver": "deterministic_baseline",
        "plans": plans,
    }
    evidence_items = [
        evidence(
            f"Projected unmet units after plan '{plan['label']}'",
            plan["projected_unmet_units_after"],
            "strategy_plan",
            recipient.facility.id,
            ctx.as_of,
        )
        for plan in plans
    ]
    return ToolResult(
        output,
        f"{len(plans)} plans compared; recommended: {output['recommended_plan_code']}.",
        evidence_items,
        [link("Redistribution strategies", "/redistribution")],
    )
