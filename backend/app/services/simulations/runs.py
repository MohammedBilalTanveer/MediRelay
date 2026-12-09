"""Scenario in-memory computation and persisted run orchestration."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.algorithms import scenario as sc
from app.algorithms.enums import AlgorithmVersion, CreatedSource
from app.algorithms.types import Policy
from app.core.clock import Clock
from app.core.demo import DEMO_OPERATOR_LABEL
from app.core.errors import BusinessValidationError
from app.models import ScenarioRun
from app.schemas import simulations as sch
from app.services.audit import write_audit
from app.services.simulations.conversion import require_exist, to_engine
from app.services.simulations.presentation import results_doc
from app.services.simulations.snapshot import build_snapshot

ALGORITHM_VERSION = AlgorithmVersion.SCENARIO
ENTITY = "scenario_run"


@dataclass(frozen=True, slots=True)
class ComputedRun:
    as_of: date
    events: list[sc.ScenarioEvent]
    horizon_days: int
    baseline_snapshot: sc.NetworkSnapshot
    results: dict[str, Any]


def compute_run(
    session: Session,
    clock: Clock,
    policy: Policy,
    body: sch.ScenarioRunCreate,
) -> ComputedRun:
    as_of = clock.today()
    require_exist(session, body.events)
    events = [to_engine(event) for event in body.events]
    try:
        sc.validate_events(events, policy.max_scenario_events)
        sc.validate_horizon(body.horizon_days)
        baseline_snapshot = build_snapshot(session, as_of)
        sc.check_references(baseline_snapshot, events)
        scenario_snapshot = sc.apply_events(baseline_snapshot, events)
    except sc.ScenarioValidationError as exc:
        raise BusinessValidationError(
            str(exc),
            code="VALIDATION_ERROR",
        ) from exc
    baseline = sc.evaluate_snapshot(baseline_snapshot, policy, body.horizon_days)
    scenario = sc.evaluate_snapshot(scenario_snapshot, policy, body.horizon_days)
    results = results_doc(baseline, scenario, body.horizon_days)
    results["results_sha256"] = sc.sha256_hex(results)
    return ComputedRun(
        as_of,
        events,
        body.horizon_days,
        baseline_snapshot,
        results,
    )


def run_scenario(
    session: Session,
    clock: Clock,
    policy: Policy,
    body: sch.ScenarioRunCreate,
) -> uuid.UUID:
    computed = compute_run(session, clock, policy, body)
    snapshot_document = sc.snapshot_document(computed.baseline_snapshot)
    run_id = uuid.uuid4()
    row = ScenarioRun(
        id=run_id,
        name=body.name,
        scenario_type=computed.events[0].type.value,
        input_parameters={
            "as_of": computed.as_of.isoformat(),
            "horizon_days": computed.horizon_days,
            "events": [event.model_dump(mode="json") for event in body.events],
            "created_by": DEMO_OPERATOR_LABEL,
        },
        baseline_snapshot=snapshot_document,
        snapshot_sha256=sc.sha256_hex(snapshot_document),
        simulation_results=computed.results,
        algorithm_version=ALGORITHM_VERSION.value,
        created_source=CreatedSource.DEMO_UI.value,
    )
    session.add(row)
    write_audit(
        session,
        clock,
        action="SCENARIO_RUN_CREATED",
        entity_type=ENTITY,
        entity_id=run_id,
        before=None,
        after={
            "name": body.name,
            "event_types": [event.type.value for event in computed.events],
            "snapshot_sha256": row.snapshot_sha256,
            "live_inventory_unchanged": True,
        },
    )
    session.commit()
    return run_id
