"""Stockout forecast shapes (API_CONTRACT §3.7)."""

from __future__ import annotations

import uuid
from datetime import date

from app.algorithms.enums import (
    AdcMethod,
    ConsumptionDataStatus,
    DataQualityStatus,
    InboundClassification,
    InboundSourceType,
    StockoutRiskLevel,
)
from app.schemas.common import ApiModel
from app.schemas.refs import AnalyticsMeta, FacilityRef, MedicineRef


class StockoutRiskRow(ApiModel):
    facility: FacilityRef
    medicine: MedicineRef
    usable_available_quantity: int
    adjusted_adc: float | None
    days_of_cover: float | None
    projected_stockout_date: date | None
    days_until_stockout: int | None
    lead_time_days: int | None
    lead_time_known: bool
    risk_level: StockoutRiskLevel
    data_quality_status: DataQualityStatus
    reason_codes: list[str]


class StockoutRiskPage(ApiModel):
    items: list[StockoutRiskRow]
    total: int
    page: int
    page_size: int
    meta: AnalyticsMeta


class Quantities(ApiModel):
    on_hand_total: int
    usable_quantity: int
    reserved_quantity: int
    usable_available_quantity: int
    blocked_quantity: int
    expired_quantity: int


class DemandWeights(ApiModel):
    adc_30: float
    adc_7: float


class Demand(ApiModel):
    adc_7: float | None
    adc_30: float | None
    adc_90: float | None
    observed_days_7: int
    observed_days_30: int
    observed_days_90: int
    imputed_days_30: int
    missing_days_30: int
    completeness_30: float
    adjusted_adc: float | None
    method: AdcMethod
    weights: DemandWeights


class HistoryDay(ApiModel):
    date: date
    quantity: int | None
    data_status: ConsumptionDataStatus


class ProjectionDayOut(ApiModel):
    date: date
    opening_available: float
    arrivals: float
    expired: float
    consumed: float
    unmet: float
    closing_available: float


class InboundOut(ApiModel):
    source_type: InboundSourceType
    source_id: uuid.UUID
    reference_code: str
    quantity: int
    expected_arrival_date: date
    status: str
    classification: InboundClassification
    counted: bool


class StockoutForecastDetail(ApiModel):
    meta: AnalyticsMeta
    facility: FacilityRef
    medicine: MedicineRef
    quantities: Quantities
    demand: Demand
    history: list[HistoryDay]
    projection: list[ProjectionDayOut]
    inbound: list[InboundOut]
    days_of_cover: float | None
    projected_stockout_date: date | None
    days_until_stockout: int | None
    reorder_point: int | None
    lead_time_days: int | None
    lead_time_known: bool
    safety_buffer_days: int
    horizon_days: int
    effective_horizon_days: int
    risk_level: StockoutRiskLevel
    data_quality_status: DataQualityStatus
    explanation: str
