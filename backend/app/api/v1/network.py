"""Network overview for the Digital Twin (API_CONTRACT §3.13)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import ClockDep, DbSession, PolicyDep
from app.schemas.insights import EquityReport
from app.schemas.network import NetworkOverview
from app.services.insights import equity_report
from app.services.network import network_overview
from app.services.refs import load_refs

router = APIRouter(prefix="/network", tags=["network"])


@router.get("/overview", response_model=NetworkOverview)
def get_network_overview(session: DbSession, clock: ClockDep, policy: PolicyDep) -> NetworkOverview:
    """Facilities, routes and active transfers for the Digital Twin and its 2D fallback."""
    facilities, medicines = load_refs(session)
    return network_overview(session, clock.today(), policy, facilities, medicines)


@router.get("/equity", response_model=EquityReport)
def get_equity(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    lookback_days: Annotated[int, Query(ge=7, le=90)] = 30,
) -> EquityReport:
    """Resource-equity diagnostic per facility (API_CONTRACT §3.9b, EQ1-EQ3). Counts only."""
    return equity_report(session, clock.today(), policy, lookback_days)
