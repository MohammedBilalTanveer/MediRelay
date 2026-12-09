"""Scenario simulator (API_CONTRACT 3.14). Runs are demo actions; reads are public."""

from __future__ import annotations

import uuid

from fastapi import APIRouter
from fastapi import status as http_status

from app.api.deps import ClockDep, DbSession, DemoActions, PolicyDep, require_permission
from app.api.pagination import PageDep
from app.schemas import simulations as sch
from app.schemas.refs import Page
from app.schemas.workflow import TransferDetail
from app.services import simulations as svc

router = APIRouter(
    prefix="/simulations",
    tags=["simulations"],
    dependencies=[require_permission("simulation.read")],
)


@router.post(
    "/run",
    response_model=sch.ScenarioRun,
    status_code=http_status.HTTP_201_CREATED,
    dependencies=[DemoActions, require_permission("simulation.run")],
)
def run_simulation(
    body: sch.ScenarioRunCreate, session: DbSession, clock: ClockDep, policy: PolicyDep
) -> sch.ScenarioRun:
    """Run 1-5 events on an isolated snapshot; live inventory is never modified."""
    run_id = svc.run_scenario(session, clock, policy, body)
    return svc.run_detail(svc.get_run(session, run_id))


@router.get("", response_model=Page[sch.ScenarioRunSummary])
def list_simulations(session: DbSession, paging: PageDep) -> Page[sch.ScenarioRunSummary]:
    return svc.list_runs(session, paging.offset, paging.page_size, paging.page)


@router.get("/{scenario_id}", response_model=sch.ScenarioRun)
def get_simulation(scenario_id: uuid.UUID, session: DbSession) -> sch.ScenarioRun:
    return svc.run_detail(svc.get_run(session, scenario_id))


@router.get("/{scenario_id}/comparison", response_model=sch.ScenarioComparison)
def get_comparison(
    scenario_id: uuid.UUID, session: DbSession, policy: PolicyDep
) -> sch.ScenarioComparison:
    return svc.comparison(session, policy, scenario_id)


@router.post(
    "/{scenario_id}/proposals",
    response_model=TransferDetail,
    status_code=http_status.HTTP_201_CREATED,
    dependencies=[DemoActions, require_permission("transfer.proposal.create")],
)
def create_proposal_from_scenario(
    scenario_id: uuid.UUID,
    body: sch.ScenarioProposalCreate,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
) -> TransferDetail:
    """SC7: re-run T2 on live data; 422 if live data no longer supports the transfer."""
    return svc.create_proposal(session, clock, policy, scenario_id, body)
