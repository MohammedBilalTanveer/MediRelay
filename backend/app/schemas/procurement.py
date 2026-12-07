"""Procurement recommendation shapes (API_CONTRACT §3.12)."""

from __future__ import annotations

import uuid
from datetime import date

from app.algorithms.enums import ProcurementRecommendationStatus
from app.schemas.common import ApiModel
from app.schemas.refs import AnalyticsMeta, FacilityRef, MedicineRef, WarningItem


class SupplierRef(ApiModel):
    id: uuid.UUID
    code: str
    name: str


class ProcurementRecommendationOut(ApiModel):
    facility: FacilityRef
    medicine: MedicineRef
    recommendation_status: ProcurementRecommendationStatus
    lead_time_days: int | None
    lead_time_known: bool
    review_period_days: int
    planning_horizon_days: int
    adjusted_adc: float | None
    forecast_demand: int | None
    safety_stock: int | None
    target_stock: int | None
    usable_available_quantity: int
    qualifying_inbound_quantity: int
    projected_expiry_loss: int | None
    net_requirement: int | None
    conditional_inbound_quantity: int
    net_requirement_if_conditional_received: int | None
    supplier: SupplierRef | None
    pack_size: int | None
    minimum_order_quantity: int | None
    suggested_order_quantity: int | None
    estimated_arrival_date: date | None
    projected_stockout_date: date | None
    stockout_before_supplier_arrival: bool
    reason_codes: list[str]
    warnings: list[WarningItem]


class ProcurementRecommendationPage(ApiModel):
    items: list[ProcurementRecommendationOut]
    total: int
    page: int
    page_size: int
    meta: AnalyticsMeta
