"""Facilities, medicines and inventory shapes (API_CONTRACT §3.4-§3.6)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from app.algorithms.enums import (
    BatchStatus,
    MovementType,
    ReservationStatus,
    StockoutRiskLevel,
)
from app.schemas.common import ApiModel
from app.schemas.refs import AnalyticsMeta, FacilityRef, MedicineRef, RiskCounts


class FacilitySummary(FacilityRef):
    region: str
    priority_tier: int
    has_cold_chain_storage: bool
    latitude: float
    longitude: float
    location_is_synthetic: Literal[True] = True
    risk_counts: RiskCounts | None


class FacilityDetail(FacilitySummary):
    open_transfers_in: int
    open_transfers_out: int
    batch_count: int


class FacilityInventoryItem(ApiModel):
    medicine: MedicineRef
    on_hand_total: int
    usable_quantity: int
    reserved_quantity: int
    usable_available_quantity: int
    blocked_quantity: int
    expired_quantity: int
    batch_count: int
    nearest_expiry: date | None
    days_of_cover: float | None
    risk_level: StockoutRiskLevel


class FacilityInventorySummary(ApiModel):
    meta: AnalyticsMeta
    facility: FacilityRef
    items: list[FacilityInventoryItem]


class Medicine(MedicineRef):
    active_ingredient: str
    units_per_pack: int | None
    is_active: bool


class BatchRow(ApiModel):
    id: uuid.UUID
    facility: FacilityRef
    medicine: MedicineRef
    batch_number: str
    manufactured_on: date | None
    expires_on: date
    days_to_expiry: int
    on_hand_quantity: int
    reserved_quantity: int
    available_quantity: int
    status: BatchStatus
    is_usable: bool
    is_expired: bool
    storage_condition_status: str | None  # D-040
    source_reference: str | None  # D-040


class Reservation(ApiModel):
    id: uuid.UUID
    transfer_proposal_id: uuid.UUID
    proposal_code: str
    quantity: int
    status: ReservationStatus
    created_at: datetime
    released_at: datetime | None


class Movement(ApiModel):
    id: uuid.UUID
    movement_type: MovementType
    quantity_delta: int
    reference_type: str | None
    reference_id: uuid.UUID | None
    business_date: date
    created_at: datetime
    actor_label: str | None  # static demo label, never a verified identity (D-044)
    actor_user_id: uuid.UUID | None = None  # static demo label, never a verified identity (D-044)


class BatchDetail(BatchRow):
    fefo_position: int | None
    reservations: list[Reservation]
    movements: list[Movement]
