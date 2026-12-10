"""Expiry risk rows (§3.8), audit entries (§3.16) and the dashboard summary (§3.3)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from app.algorithms.enums import (
    ActorType,
    DataQualityStatus,
    ExpiryAssessmentStatus,
    ExpiryRecommendedAction,
    ExpiryRiskLevel,
)
from app.schemas.common import ApiModel
from app.schemas.forecast import StockoutRiskRow
from app.schemas.refs import AnalyticsMeta, FacilityRef, MedicineRef, RiskCounts


class ExpiryRiskRow(ApiModel):
    batch_id: uuid.UUID
    batch_number: str
    facility: FacilityRef
    medicine: MedicineRef
    expires_on: date
    days_to_expiry: int
    on_hand_quantity: int
    reserved_quantity: int
    available_quantity: int
    adjusted_adc: float | None
    projected_consumed_before_expiry: int | None
    projected_residual_at_expiry: int | None
    assessment_status: ExpiryAssessmentStatus
    risk_level: ExpiryRiskLevel | None
    recommended_action: ExpiryRecommendedAction
    data_quality_status: DataQualityStatus
    reason_codes: list[str]


class ExpiryRiskPage(ApiModel):
    items: list[ExpiryRiskRow]
    total: int
    page: int
    page_size: int
    meta: AnalyticsMeta


class AuditLogEntry(ApiModel):
    id: uuid.UUID
    actor_type: ActorType
    actor_label: str
    actor_user_id: uuid.UUID | None
    actor_role_code: str | None
    scope_organization_ids: list[uuid.UUID]
    scope_facility_ids: list[uuid.UUID]
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    before_state: dict[str, Any] | None
    after_state: dict[str, Any] | None
    reason: str | None
    created_at: datetime


class DashboardKpis(ApiModel):
    facilities_monitored: int
    medicines_tracked: int
    stockout_risk_counts: RiskCounts
    expiry_at_risk_batches: int
    pending_transfer_approvals: int
    pending_procurement_approvals: int
    pending_approvals: int
    transfers_in_transit: int
    # D-058: period-scoped KPIs (upgrade U2)
    window_days: int
    approved_transfers_in_window: int
    demand_anomalies_in_window: int
    procurement_actions: int


class FacilityHealth(ApiModel):
    facility: FacilityRef
    risk_counts: RiskCounts


class DashboardSummary(ApiModel):
    meta: AnalyticsMeta
    kpis: DashboardKpis
    critical_items: list[StockoutRiskRow]
    facility_health: list[FacilityHealth]
    upcoming_expiry: list[ExpiryRiskRow]
    recent_activity: list[AuditLogEntry]
