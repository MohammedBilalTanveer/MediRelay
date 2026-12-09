"""Read-only explanation tool combining forecast, redistribution, and procurement results."""

from __future__ import annotations

from typing import Any

from app.algorithms.enums import CandidateStatus
from app.schemas.assistant import AssistantEvidence
from app.services import redistribution as redistribution_service
from app.services import stockout
from app.services.assistant.tool_support import (
    date_string,
    evidence,
    link,
    medicine_label,
    procurement_item,
    require_facility,
    require_medicine,
    risk_evidence,
)
from app.services.assistant.types import ExplainInput, ToolContext, ToolResult
from app.services.forecasting import forecast_pairs
from app.services.procurement import procurement_rows
from app.services.refs import load_refs


def explain_pair(ctx: ToolContext, inp: ExplainInput) -> ToolResult:
    require_facility(ctx.session, inp.facility_id, ctx.facility_ids)
    require_medicine(ctx.session, inp.medicine_id)
    facilities, medicines = load_refs(ctx.session)
    facility, medicine = facilities[inp.facility_id], medicines[inp.medicine_id]
    forecasts = forecast_pairs(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        facility_ids=[inp.facility_id],
        medicine_ids=[inp.medicine_id],
    )
    pair = forecasts.get((inp.facility_id, inp.medicine_id))
    output: dict[str, Any] = {
        "as_of": date_string(ctx.as_of),
        "facility": facility.name,
        "facility_id": str(facility.id),
        "medicine": medicine_label(medicine),
        "medicine_id": str(medicine.id),
        "unit": medicine.base_unit,
        "explanation": None,
        "risk_level": None,
        "top_redistribution": None,
        "procurement": None,
    }
    evidence_items: list[AssistantEvidence] = []
    links = [
        link(
            f"Forecast: {medicine.name} at {facility.name}",
            f"/forecasts/{facility.id}/{medicine.id}",
        )
    ]
    if pair is None:
        output["explanation"] = (
            "No inventory or consumption data exists for this facility and medicine."
        )
        return ToolResult(output, "No data for this pair.", evidence_items, links)
    forecast = pair[1]
    output["explanation"] = stockout.explanation(forecast, facility, medicine)
    output["risk_level"] = forecast.risk_level.value
    output["days_until_stockout"] = forecast.days_until_stockout
    output["projected_stockout_date"] = date_string(forecast.projected_stockout_date)
    output["usable_available_quantity"] = forecast.quantities.usable_available_quantity
    row = stockout.risk_row(forecast, facility, medicine)
    evidence_items += risk_evidence([row], ctx.as_of)
    redistribution = redistribution_service.redistribution_options(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        inp.facility_id,
        inp.medicine_id,
        None,
        facility_ids=ctx.facility_ids,
    )
    top = next(
        (
            candidate
            for candidate in redistribution.candidates
            if candidate.status is CandidateStatus.FEASIBLE
        ),
        None,
    )
    if top is not None:
        output["top_redistribution"] = {
            "donor": top.donor.name,
            "donor_id": str(top.donor.id),
            "transfer_quantity": top.transfer_quantity,
            "estimated_arrival_date": date_string(top.estimated_arrival_date),
        }
        evidence_items.append(
            evidence(
                f"Top donor transfer quantity ({medicine.base_unit}) from {top.donor.name}",
                top.transfer_quantity,
                "facility",
                top.donor.id,
                ctx.as_of,
            )
        )
        links.append(link("Redistribution options", "/redistribution"))
    procurement, _ = procurement_rows(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        facilities,
        medicines,
        facility_ids=[inp.facility_id],
        medicine_ids=[inp.medicine_id],
    )
    if procurement:
        output["procurement"] = procurement_item(procurement[0])
        links.append(link("Procurement recommendations", "/procurement"))
    return ToolResult(
        output, f"Explained {medicine.name} at {facility.name}.", evidence_items, links
    )
