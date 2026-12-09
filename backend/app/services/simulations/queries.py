"""Scenario run list/detail database queries and response presentation."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import CreatedSource, ScenarioEventType
from app.api.pagination import count_rows
from app.core.errors import NotFoundError
from app.models import ScenarioRun
from app.schemas import simulations as sch
from app.schemas.refs import Page


def event_types(row: ScenarioRun) -> list[ScenarioEventType]:
    seen = dict.fromkeys(
        ScenarioEventType(event["type"]) for event in row.input_parameters["events"]
    )
    return list(seen)


def run_summary(row: ScenarioRun) -> sch.ScenarioRunSummary:
    return sch.ScenarioRunSummary(
        id=row.id,
        name=row.name,
        as_of=date.fromisoformat(row.input_parameters["as_of"]),
        event_types=event_types(row),
        created_source=CreatedSource(row.created_source),
        created_at=row.created_at,
    )


def run_detail(row: ScenarioRun) -> sch.ScenarioRun:
    summary = run_summary(row)
    return sch.ScenarioRun(
        **summary.model_dump(),
        events=row.input_parameters["events"],
        horizon_days=row.input_parameters["horizon_days"],
        algorithm_version=row.algorithm_version,
        snapshot_sha256=row.snapshot_sha256,
        results_sha256=row.simulation_results["results_sha256"],
    )


def get_run(session: Session, scenario_id: uuid.UUID) -> ScenarioRun:
    row = session.get(ScenarioRun, scenario_id)
    if row is None:
        raise NotFoundError("Scenario run not found.")
    return row


def list_runs(
    session: Session,
    offset: int,
    page_size: int,
    page: int,
) -> Page[sch.ScenarioRunSummary]:
    statement = select(ScenarioRun).order_by(
        ScenarioRun.created_at.desc(),
        ScenarioRun.id,
    )
    total = count_rows(session, statement)
    rows = session.scalars(statement.offset(offset).limit(page_size))
    return Page(
        items=[run_summary(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
