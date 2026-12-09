"""Compatibility facade for the modular scenario engine.

Pure scenario contracts, snapshots, transformations, serialization and evaluation live in
focused sibling modules. This public import path remains stable for services and tests.
"""

from __future__ import annotations

import app.algorithms.scenario_evaluation as _scenario_evaluation
from app.algorithms.forecasting import forecast_stockout
from app.algorithms.scenario_evaluation import (
    ACTION_RISKS,
    Evaluation,
    PairOutcome,
    RecommendedAction,
    is_changed,
    is_newly_critical_or_high,
)
from app.algorithms.scenario_events import (
    DELAY_MAX,
    DELAY_MIN,
    EXTRA_DAYS_MAX,
    EXTRA_DAYS_MIN,
    MAX_HORIZON_DAYS,
    MIN_EVENTS,
    MIN_HORIZON_DAYS,
    ROUTE_MODES,
    SURGE_MAX,
    SURGE_MIN,
    BatchRecall,
    DemandSurge,
    FacilityOutage,
    RouteDisruption,
    ScenarioEvent,
    ScenarioValidationError,
    SupplierDelay,
    validate_events,
    validate_horizon,
)
from app.algorithms.scenario_serialization import (
    canonical_json,
    sha256_hex,
    snapshot_document,
)
from app.algorithms.scenario_snapshot import (
    NetworkSnapshot,
    SnapshotPair,
    SnapshotRoute,
    check_references,
)
from app.algorithms.scenario_transformations import apply_events
from app.algorithms.types import Policy


def evaluate_snapshot(
    snapshot: NetworkSnapshot,
    policy: Policy,
    horizon_days: int,
) -> Evaluation:
    """Compatibility wrapper that preserves the facade's patchable forecast call."""
    _scenario_evaluation.forecast_stockout = forecast_stockout
    return _scenario_evaluation.evaluate_snapshot(snapshot, policy, horizon_days)


__all__ = [
    "ACTION_RISKS",
    "DELAY_MAX",
    "DELAY_MIN",
    "EXTRA_DAYS_MAX",
    "EXTRA_DAYS_MIN",
    "MAX_HORIZON_DAYS",
    "MIN_EVENTS",
    "MIN_HORIZON_DAYS",
    "ROUTE_MODES",
    "SURGE_MAX",
    "SURGE_MIN",
    "BatchRecall",
    "DemandSurge",
    "Evaluation",
    "FacilityOutage",
    "NetworkSnapshot",
    "PairOutcome",
    "RecommendedAction",
    "RouteDisruption",
    "ScenarioEvent",
    "ScenarioValidationError",
    "SnapshotPair",
    "SnapshotRoute",
    "SupplierDelay",
    "apply_events",
    "canonical_json",
    "check_references",
    "evaluate_snapshot",
    "is_changed",
    "is_newly_critical_or_high",
    "sha256_hex",
    "snapshot_document",
    "validate_events",
    "validate_horizon",
]
