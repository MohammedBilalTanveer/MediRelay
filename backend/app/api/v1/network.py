"""Network overview for the Digital Twin (API_CONTRACT §3.13)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ClockDep, DbSession, PolicyDep
from app.schemas.network import NetworkOverview
from app.services.network import network_overview
from app.services.refs import load_refs

router = APIRouter(prefix="/network", tags=["network"])


@router.get("/overview", response_model=NetworkOverview)
def get_network_overview(session: DbSession, clock: ClockDep, policy: PolicyDep) -> NetworkOverview:
    """Facilities, routes and active transfers for the Digital Twin and its 2D fallback."""
    facilities, medicines = load_refs(session)
    return network_overview(session, clock.today(), policy, facilities, medicines)
