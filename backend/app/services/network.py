"""Network overview assembly: per-facility counts from the existing engines (no new formulas)."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import AlgorithmVersion, ExpiryRiskLevel, RouteStatus, TransferStatus
from app.algorithms.redistribution import ceil_units
from app.algorithms.types import DomainWarning, Policy, StockoutForecast
from app.models import Facility, TransferProposal, TransportRoute
from app.schemas.network import (
    NetworkEdge,
    NetworkNode,
    NetworkOverview,
    NetworkTransfer,
    NodeLayout,
)
from app.schemas.refs import FacilityRef, MedicineRef
from app.services.expiry import expiry_rows
from app.services.forecasting import analytics_meta, forecast_pairs, risk_counts

ACTIVE_TRANSFER_STATUSES = (
    TransferStatus.PROPOSED,
    TransferStatus.APPROVED,
    TransferStatus.DISPATCHED_SIMULATED,
)
EXPIRY_AT_RISK = (ExpiryRiskLevel.HIGH, ExpiryRiskLevel.MEDIUM)
_PADDING = Decimal("0.08")
NETWORK_LIMITATION = (
    "Node positions are a schematic layout derived from synthetic coordinates, "
    "not a geographic map."
)


def schematic_layout(
    points: dict[uuid.UUID, tuple[Decimal, Decimal]],
) -> dict[uuid.UUID, NodeLayout]:
    """Min-max normalise (latitude, longitude) into [pad, 1 - pad]; north is up (small y)."""
    if not points:
        return {}
    lats = [lat for lat, _ in points.values()]
    lons = [lon for _, lon in points.values()]
    lat_low, lon_low = min(lats), min(lons)
    lat_span = (max(lats) - lat_low) or Decimal(1)
    lon_span = (max(lons) - lon_low) or Decimal(1)
    scale = 1 - 2 * _PADDING

    def norm(value: Decimal, low: Decimal, span: Decimal) -> Decimal:
        return _PADDING + (value - low) / span * scale

    return {
        fid: NodeLayout(
            x=round(float(norm(lon, lon_low, lon_span)), 4),
            y=round(float(1 - norm(lat, lat_low, lat_span)), 4),
        )
        for fid, (lat, lon) in points.items()
    }


def has_surplus(forecast: StockoutForecast, policy: Policy) -> bool:
    """Q6/Q7: usable available above protected stock. Undefined demand => no surplus claimed."""
    adc = forecast.demand.adjusted_adc
    if adc is None:
        return False
    lead = forecast.lead_time_days
    if not forecast.lead_time_known or lead is None:
        lead = policy.unknown_lead_time_days
    protected = ceil_units(adc * (lead + policy.safety_buffer_days))
    return forecast.quantities.usable_available_quantity > protected


def network_overview(
    session: Session,
    as_of: date,
    policy: Policy,
    facilities: dict[uuid.UUID, FacilityRef],
    medicines: dict[uuid.UUID, MedicineRef],
    facility_ids: Collection[uuid.UUID] | None = None,
) -> NetworkOverview:
    facility_stmt = select(Facility).order_by(Facility.code)
    if facility_ids is not None:
        facility_stmt = facility_stmt.where(Facility.id.in_(facility_ids))
    rows = list(session.scalars(facility_stmt))
    forecasts = forecast_pairs(session, as_of, policy, facility_ids=facility_ids)
    expiry, expiry_warnings = expiry_rows(
        session,
        as_of,
        policy,
        facilities,
        medicines,
        facility_ids=facility_ids,
    )
    warnings: list[DomainWarning] = [w for _, f in forecasts.values() for w in f.warnings]
    warnings.extend(expiry_warnings)

    by_facility: dict[uuid.UUID, list[StockoutForecast]] = {}
    for (fid, _), (_, forecast) in forecasts.items():
        by_facility.setdefault(fid, []).append(forecast)

    layout = schematic_layout({f.id: (f.latitude, f.longitude) for f in rows})
    nodes = [
        NetworkNode(
            facility=facilities[f.id],
            layout=layout[f.id],
            latitude=float(f.latitude),
            longitude=float(f.longitude),
            has_cold_chain_storage=f.has_cold_chain_storage,
            risk_counts=risk_counts(fc.risk_level for fc in by_facility.get(f.id, [])),
            expiry_at_risk_batches=sum(
                1 for e in expiry if e.facility.id == f.id and e.risk_level in EXPIRY_AT_RISK
            ),
            surplus_medicine_count=sum(
                1 for fc in by_facility.get(f.id, []) if has_surplus(fc, policy)
            ),
        )
        for f in rows
    ]
    route_stmt = select(TransportRoute)
    if facility_ids is not None:
        route_stmt = route_stmt.where(
            TransportRoute.from_facility_id.in_(facility_ids),
            TransportRoute.to_facility_id.in_(facility_ids),
        )
    routes = session.scalars(
        route_stmt.order_by(TransportRoute.from_facility_id, TransportRoute.to_facility_id)
    )
    edges = [
        NetworkEdge(
            route_id=r.id,
            from_facility_id=r.from_facility_id,
            to_facility_id=r.to_facility_id,
            transit_days=r.transit_days,
            distance_km=float(r.distance_km) if r.distance_km is not None else None,
            cold_chain_capable=r.cold_chain_capable,
            status=RouteStatus(r.status),
        )
        for r in routes
    ]
    active_stmt = select(TransferProposal).where(
        TransferProposal.status.in_([s.value for s in ACTIVE_TRANSFER_STATUSES])
    )
    if facility_ids is not None:
        active_stmt = active_stmt.where(
            TransferProposal.donor_facility_id.in_(facility_ids),
            TransferProposal.recipient_facility_id.in_(facility_ids),
        )
    active = session.scalars(active_stmt.order_by(TransferProposal.proposal_code))
    transfers = [
        NetworkTransfer(
            transfer_id=t.id,
            proposal_code=t.proposal_code,
            donor_facility_id=t.donor_facility_id,
            recipient_facility_id=t.recipient_facility_id,
            medicine=medicines[t.medicine_id],
            status=TransferStatus(t.status),
            quantity=t.proposed_quantity,
        )
        for t in active
    ]
    meta = analytics_meta(as_of, AlgorithmVersion.FORECAST, policy, warnings=warnings)
    meta.limitations.append(NETWORK_LIMITATION)
    return NetworkOverview(meta=meta, nodes=nodes, edges=edges, transfers=transfers)
