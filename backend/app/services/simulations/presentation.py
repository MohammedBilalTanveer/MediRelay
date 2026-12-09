"""JSON-safe scenario result document construction."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.algorithms import scenario as sc


def action_doc(action: sc.RecommendedAction) -> dict[str, Any]:
    return {
        "type": action.type,
        "donor_id": action.donor_id,
        "quantity": action.quantity,
    }


def outcome_doc(outcome: sc.PairOutcome) -> dict[str, Any]:
    return {
        "risk": outcome.risk_level.value,
        "stockout_date": (outcome.stockout_date.isoformat() if outcome.stockout_date else None),
        "days_of_cover": (
            float(outcome.days_of_cover.quantize(Decimal("0.01")))
            if outcome.days_of_cover is not None
            else None
        ),
        "unmet": outcome.unmet_units,
        "residual": outcome.expiry_residual_units,
        "procurement": outcome.procurement_units,
        "action": action_doc(outcome.action),
    }


def results_doc(
    baseline: sc.Evaluation,
    scenario: sc.Evaluation,
    horizon_days: int,
) -> dict[str, Any]:
    pairs = [
        {
            "facility_id": before.facility_id,
            "medicine_id": before.medicine_id,
            "baseline": outcome_doc(before),
            "scenario": outcome_doc(after),
            "changed": sc.is_changed(before, after),
            "newly_critical_or_high": sc.is_newly_critical_or_high(
                before,
                after,
            ),
        }
        for before, after in zip(
            baseline.outcomes,
            scenario.outcomes,
            strict=True,
        )
    ]
    warnings = {
        warning.code.value: warning.message for warning in (*baseline.warnings, *scenario.warnings)
    }
    return {
        "horizon_days": horizon_days,
        "pairs": pairs,
        "warnings": warnings,
    }
