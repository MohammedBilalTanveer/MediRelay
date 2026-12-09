"""Isolated, non-persisting scenario simulation tool."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import ValidationError

from app.core.errors import AppError
from app.schemas import simulations as sim_sch
from app.services import simulations as simulations_service
from app.services.assistant.tool_support import date_string, evidence, link, medicine_label
from app.services.assistant.types import MAX_ROWS, ScenarioInput, ToolContext, ToolError, ToolResult
from app.services.refs import load_refs


def run_scenario(ctx: ToolContext, inp: ScenarioInput) -> ToolResult:
    fields_by_type: dict[str, tuple[str, ...]] = {
        "demand_surge": ("facility_id", "medicine_id", "multiplier"),
        "supplier_delay": ("shipment_id", "delay_days"),
        "facility_outage": ("facility_id",),
        "batch_recall": ("batch_id",),
        "route_disruption": ("route_id", "mode", "extra_days"),
    }
    event: dict[str, Any] = {"type": inp.scenario_type}
    for name in fields_by_type[inp.scenario_type]:
        value = getattr(inp, name)
        if value is not None:
            event[name] = str(value) if isinstance(value, uuid.UUID) else value
    try:
        body = sim_sch.ScenarioRunCreate.model_validate(
            {"name": "Assistant what-if", "horizon_days": inp.horizon_days, "events": [event]}
        )
    except ValidationError as exc:
        fields = sorted(
            {".".join(str(part) for part in error["loc"][-1:]) for error in exc.errors()}
        )
        raise ToolError(f"Invalid scenario input (fields: {', '.join(fields)}).") from exc
    try:
        computed = simulations_service.compute_run(
            ctx.session,
            ctx.clock,
            ctx.policy,
            body,
            facility_ids=ctx.facility_ids,
        )
    except AppError as exc:
        raise ToolError(exc.message) from exc
    facilities, medicines = load_refs(ctx.session)
    comparison = simulations_service.comparison_from_results(
        facilities, medicines, ctx.policy, computed.results, computed.as_of
    )
    changed = comparison.changed_pairs[:MAX_ROWS]
    params = [
        f"{key} {value}"
        for key, value in event.items()
        if key != "type" and not str(key).endswith("_id")
    ]
    names = [
        facilities[uuid.UUID(event["facility_id"])].name if "facility_id" in event else "",
        medicines[uuid.UUID(event["medicine_id"])].name if "medicine_id" in event else "",
    ]
    event_summary = " ".join([inp.scenario_type, *params, *(f"[{name}]" for name in names if name)])
    output = {
        "event_summary": event_summary,
        "as_of": date_string(computed.as_of),
        "simulation_only": True,
        "persisted": False,
        "scenario_type": inp.scenario_type,
        "horizon_days": inp.horizon_days,
        "pairs_evaluated": comparison.summary.pairs_evaluated,
        "changed_pairs": comparison.summary.changed_pairs,
        "newly_critical_or_high": comparison.summary.newly_critical_or_high,
        "risk_counts_baseline": comparison.risk_counts.baseline.model_dump(),
        "risk_counts_scenario": comparison.risk_counts.scenario.model_dump(),
        "per_medicine": [
            {
                "medicine": medicine_label(pair.medicine),
                "unit": pair.medicine.base_unit,
                "baseline_unmet_units": pair.baseline_unmet_units,
                "scenario_unmet_units": pair.scenario_unmet_units,
            }
            for pair in comparison.per_medicine[:MAX_ROWS]
        ],
        "changed_pair_items": [
            {
                "facility": pair.facility.name,
                "facility_id": str(pair.facility.id),
                "medicine": medicine_label(pair.medicine),
                "medicine_id": str(pair.medicine.id),
                "baseline_risk": pair.baseline_risk.value,
                "scenario_risk": pair.scenario_risk.value,
                "baseline_stockout_date": date_string(pair.baseline_stockout_date),
                "scenario_stockout_date": date_string(pair.scenario_stockout_date),
            }
            for pair in changed
        ],
        "label": sim_sch.SIMULATION_LABEL,
    }
    evidence_items = [
        evidence(
            "Pairs whose risk changes in the scenario",
            comparison.summary.changed_pairs,
            "scenario",
            None,
            computed.as_of,
        ),
        evidence(
            "Pairs newly critical or high in the scenario",
            comparison.summary.newly_critical_or_high,
            "scenario",
            None,
            computed.as_of,
        ),
    ]
    return ToolResult(
        output,
        f"Simulation only: {comparison.summary.changed_pairs} of "
        f"{comparison.summary.pairs_evaluated} pairs change.",
        evidence_items,
        [link("Crisis Lab simulations", "/simulations")],
    )
