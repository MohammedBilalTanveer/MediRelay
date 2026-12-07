"""Network overview for the Digital Twin (API_CONTRACT §3.13). Layout is schematic, not a map."""

from __future__ import annotations

import uuid
from typing import Literal

from app.algorithms.enums import RouteStatus, TransferStatus
from app.schemas.common import ApiModel
from app.schemas.refs import AnalyticsMeta, FacilityRef, MedicineRef, RiskCounts


class NodeLayout(ApiModel):
    x: float
    y: float


class NetworkNode(ApiModel):
    facility: FacilityRef
    layout: NodeLayout
    latitude: float
    longitude: float
    has_cold_chain_storage: bool
    risk_counts: RiskCounts
    expiry_at_risk_batches: int
    surplus_medicine_count: int


class NetworkEdge(ApiModel):
    route_id: uuid.UUID
    from_facility_id: uuid.UUID
    to_facility_id: uuid.UUID
    transit_days: int
    distance_km: float | None
    cold_chain_capable: bool
    status: RouteStatus
    is_synthetic: Literal[True] = True


class NetworkTransfer(ApiModel):
    transfer_id: uuid.UUID
    proposal_code: str
    donor_facility_id: uuid.UUID
    recipient_facility_id: uuid.UUID
    medicine: MedicineRef
    status: TransferStatus
    quantity: int


class NetworkOverview(ApiModel):
    meta: AnalyticsMeta
    coordinate_system: Literal["schematic_normalised"] = "schematic_normalised"
    location_is_synthetic: Literal[True] = True
    nodes: list[NetworkNode]
    edges: list[NetworkEdge]
    transfers: list[NetworkTransfer]
