"""Scenario persisted and in-memory comparison response aggregation."""

from __future__ import annotations

import uuid
from collections import Counter
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.algorithms.enums import AlgorithmVersion, ReasonCode, StockoutRiskLevel
from app.algorithms.types import DomainWarning, Policy
from app.core.actors import ActorContext
from app.schemas import simulations as sch
from app.schemas.refs import FacilityRef, MedicineRef, RiskCounts
from app.services.forecasting import analytics_meta
from app.services.refs import load_refs
from app.services.simulations.queries import get_run

ALGORITHM_VERSION = AlgorithmVersion.SCENARIO

SIM_ASSUMPTIONS: tuple[str, ...] = (
    "Baseline and scenario run the same stockout, expiry, procurement and redistribution engines "
    "on isolated snapshots of live data; the live ledger is never modified (SC1-SC3).",
    "demand_surge multiplies recorded daily consumption (rounded up) for the whole horizon.",
    "facility_outage closes the facility (never a donor or valid recipient) and makes all its "
    "routes unavailable; its own demand continues.",
    "Recommended actions are evaluated only for critical/high pairs; unit counts are summed per "
    "medicine, never across medicines.",
)


def counts(levels: list[str]) -> RiskCounts:
    counter = Counter(levels)
    return RiskCounts(**{level.value: counter.get(level.value, 0) for level in StockoutRiskLevel})


def action_out(
    document: dict[str, Any],
    facilities: dict[uuid.UUID, FacilityRef],
) -> sch.RecommendedActionOut:
    donor = facilities.get(uuid.UUID(document["donor_id"])) if document["donor_id"] else None
    return sch.RecommendedActionOut(
        type=document["type"],
        donor=donor,
        quantity=document["quantity"],
    )


def comparison(
    session: Session,
    policy: Policy,
    scenario_id: uuid.UUID,
    actor: ActorContext,
    facility_ids: frozenset[uuid.UUID] | None = None,
) -> sch.ScenarioComparison:
    row = get_run(session, scenario_id, actor, facility_ids)
    facilities, medicines = load_refs(session)
    as_of = date.fromisoformat(row.input_parameters["as_of"])
    return comparison_from_results(
        facilities,
        medicines,
        policy,
        row.simulation_results,
        as_of,
    )


def comparison_from_results(
    facilities: dict[uuid.UUID, FacilityRef],
    medicines: dict[uuid.UUID, MedicineRef],
    policy: Policy,
    results: dict[str, Any],
    as_of: date,
) -> sch.ScenarioComparison:
    pairs: list[dict[str, Any]] = results["pairs"]
    per_medicine: dict[uuid.UUID, list[int]] = {}
    per_facility: dict[uuid.UUID, tuple[list[str], list[str]]] = {}
    changed: list[sch.ChangedPair] = []
    for pair in pairs:
        facility_id = uuid.UUID(pair["facility_id"])
        medicine_id = uuid.UUID(pair["medicine_id"])
        baseline = pair["baseline"]
        scenario = pair["scenario"]
        accumulator = per_medicine.setdefault(medicine_id, [0] * 6)
        for index, key in enumerate(("unmet", "residual", "procurement")):
            accumulator[2 * index] += baseline[key]
            accumulator[2 * index + 1] += scenario[key]
        facility_baseline, facility_scenario = per_facility.setdefault(
            facility_id,
            ([], []),
        )
        facility_baseline.append(baseline["risk"])
        facility_scenario.append(scenario["risk"])
        if pair["changed"]:
            changed.append(
                sch.ChangedPair(
                    facility=facilities[facility_id],
                    medicine=medicines[medicine_id],
                    baseline_risk=StockoutRiskLevel(baseline["risk"]),
                    scenario_risk=StockoutRiskLevel(scenario["risk"]),
                    baseline_stockout_date=_date(baseline["stockout_date"]),
                    scenario_stockout_date=_date(scenario["stockout_date"]),
                    recommended_action=action_out(
                        scenario["action"],
                        facilities,
                    ),
                    baseline_recommended_action=action_out(
                        baseline["action"],
                        facilities,
                    ),
                    baseline_days_of_cover=baseline["days_of_cover"],
                    scenario_days_of_cover=scenario["days_of_cover"],
                    baseline_unmet_units=baseline["unmet"],
                    scenario_unmet_units=scenario["unmet"],
                    baseline_expiry_residual_units=baseline["residual"],
                    scenario_expiry_residual_units=scenario["residual"],
                )
            )
    changed.sort(key=lambda item: (item.facility.code, item.medicine.code))
    warnings = [
        DomainWarning(reason_code(code), message) for code, message in results["warnings"].items()
    ]
    base_meta = analytics_meta(
        as_of,
        ALGORITHM_VERSION,
        policy,
        warnings=warnings,
    )
    meta = base_meta.model_copy(update={"assumptions": [*base_meta.assumptions, *SIM_ASSUMPTIONS]})
    return sch.ScenarioComparison(
        meta=meta,
        summary=sch.ComparisonSummary(
            pairs_evaluated=len(pairs),
            changed_pairs=len(changed),
            newly_critical_or_high=sum(1 for pair in pairs if pair["newly_critical_or_high"]),
        ),
        risk_counts=sch.RiskCountsPair(
            baseline=counts([pair["baseline"]["risk"] for pair in pairs]),
            scenario=counts([pair["scenario"]["risk"] for pair in pairs]),
        ),
        per_medicine=[
            sch.PerMedicineEffect(
                medicine=medicines[medicine_id],
                baseline_unmet_units=values[0],
                scenario_unmet_units=values[1],
                baseline_expiry_residual_units=values[2],
                scenario_expiry_residual_units=values[3],
                baseline_procurement_units=values[4],
                scenario_procurement_units=values[5],
            )
            for medicine_id, values in sorted(
                per_medicine.items(),
                key=lambda item: medicines[item[0]].code,
            )
        ],
        facility_effects=[
            sch.FacilityEffect(
                facility=facilities[facility_id],
                baseline=counts(baseline_levels),
                scenario=counts(scenario_levels),
            )
            for facility_id, (
                baseline_levels,
                scenario_levels,
            ) in sorted(
                per_facility.items(),
                key=lambda item: facilities[item[0]].code,
            )
        ],
        changed_pairs=changed,
    )


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def reason_code(value: str) -> ReasonCode:
    return ReasonCode(value)
