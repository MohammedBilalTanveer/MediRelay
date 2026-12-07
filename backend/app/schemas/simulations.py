"""Scenario simulation shapes (API_CONTRACT 3.14). Mirrored in frontend types by the lead."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.algorithms.enums import CreatedSource, ScenarioEventType, StockoutRiskLevel
from app.schemas.common import ApiModel
from app.schemas.refs import AnalyticsMeta, FacilityRef, MedicineRef, RiskCounts

SIMULATION_LABEL: Literal["SIMULATION ONLY — live inventory unchanged"] = (
    "SIMULATION ONLY — live inventory unchanged"
)


class DemandSurgeEvent(ApiModel):
    type: Literal["demand_surge"]
    facility_id: uuid.UUID
    medicine_id: uuid.UUID
    multiplier: float = Field(ge=1.1, le=5.0)


class SupplierDelayEvent(ApiModel):
    type: Literal["supplier_delay"]
    shipment_id: uuid.UUID
    delay_days: int = Field(ge=1, le=90)


class FacilityOutageEvent(ApiModel):
    type: Literal["facility_outage"]
    facility_id: uuid.UUID


class BatchRecallEvent(ApiModel):
    type: Literal["batch_recall"]
    batch_id: uuid.UUID


class RouteDisruptionEvent(ApiModel):
    type: Literal["route_disruption"]
    route_id: uuid.UUID
    mode: Literal["unavailable", "delay"]
    extra_days: int | None = Field(default=None, ge=1, le=30)


ScenarioEventIn = Annotated[
    DemandSurgeEvent
    | SupplierDelayEvent
    | FacilityOutageEvent
    | BatchRecallEvent
    | RouteDisruptionEvent,
    Field(discriminator="type"),
]


class ScenarioRunCreate(ApiModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    horizon_days: int = Field(default=30, ge=7, le=90)
    events: list[ScenarioEventIn] = Field(min_length=1, max_length=5)


class ScenarioRunSummary(ApiModel):
    id: uuid.UUID
    name: str
    as_of: date
    event_types: list[ScenarioEventType]
    created_source: CreatedSource
    created_at: datetime


class ScenarioRun(ScenarioRunSummary):
    events: list[ScenarioEventIn]
    horizon_days: int
    algorithm_version: str
    snapshot_sha256: str
    results_sha256: str
    live_inventory_unchanged: Literal[True] = True
    simulation_label: Literal["SIMULATION ONLY — live inventory unchanged"] = SIMULATION_LABEL


class PerMedicineEffect(ApiModel):
    medicine: MedicineRef
    baseline_unmet_units: int
    scenario_unmet_units: int
    baseline_expiry_residual_units: int
    scenario_expiry_residual_units: int
    baseline_procurement_units: int
    scenario_procurement_units: int


class FacilityEffect(ApiModel):
    facility: FacilityRef
    baseline: RiskCounts
    scenario: RiskCounts


class RecommendedActionOut(ApiModel):
    type: Literal["redistribution", "procurement", "none"]
    donor: FacilityRef | None = None
    quantity: int | None = None


class ChangedPair(ApiModel):
    facility: FacilityRef
    medicine: MedicineRef
    baseline_risk: StockoutRiskLevel
    scenario_risk: StockoutRiskLevel
    baseline_stockout_date: date | None
    scenario_stockout_date: date | None
    recommended_action: RecommendedActionOut
    # Additive, backward-compatible detail (D-054).
    baseline_recommended_action: RecommendedActionOut
    baseline_days_of_cover: float | None
    scenario_days_of_cover: float | None
    baseline_unmet_units: int
    scenario_unmet_units: int
    baseline_expiry_residual_units: int
    scenario_expiry_residual_units: int


class ComparisonSummary(ApiModel):
    pairs_evaluated: int
    changed_pairs: int
    newly_critical_or_high: int


class RiskCountsPair(ApiModel):
    baseline: RiskCounts
    scenario: RiskCounts


class ScenarioComparison(ApiModel):
    meta: AnalyticsMeta
    simulation_label: Literal["SIMULATION ONLY — live inventory unchanged"] = SIMULATION_LABEL
    summary: ComparisonSummary
    risk_counts: RiskCountsPair
    per_medicine: list[PerMedicineEffect]
    facility_effects: list[FacilityEffect]
    changed_pairs: list[ChangedPair]


class ScenarioProposalCreate(ApiModel):
    recipient_facility_id: uuid.UUID
    medicine_id: uuid.UUID
    donor_facility_id: uuid.UUID
