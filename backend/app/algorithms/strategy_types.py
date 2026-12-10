"""Result dataclasses for the pure strategy comparison (`app.algorithms.strategy`)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.algorithms.enums import AlgorithmVersion, ReasonCode, StrategyCode
from app.algorithms.redistribution import BatchAllocation, FacilityInfo, RecipientSummary
from app.algorithms.types import DomainWarning, SupplierOption


@dataclass(frozen=True, slots=True)
class PlanTransfer:
    donor: FacilityInfo
    quantity: int
    estimated_arrival_date: date
    batches: tuple[BatchAllocation, ...]  # only batches with quantity > 0
    units_rescued_from_expiry: int


@dataclass(frozen=True, slots=True)
class PlanProcurement:
    raw_quantity: int
    suggested_quantity: int
    supplier: SupplierOption | None
    estimated_arrival_date: date | None  # None when the lead time is unknown (PR1)


@dataclass(frozen=True, slots=True)
class StrategyPlan:
    code: StrategyCode
    label: str
    feasible: bool
    transfers: tuple[PlanTransfer, ...]
    total_transfer_units: int
    donors_used: int
    latest_arrival_date: date | None  # latest transfer arrival; procurement has its own date
    procurement: PlanProcurement | None
    projected_unmet_units_after: int
    expiry_units_rescued: int
    is_preventive: bool
    reason_codes: tuple[ReasonCode, ...]


@dataclass(frozen=True, slots=True)
class StrategyResult:
    as_of: date
    recipient: RecipientSummary
    plans: tuple[StrategyPlan, ...]  # always A, B, C, D
    recommended_plan_code: StrategyCode | None  # None only when no plan is feasible
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]
    algorithm_version: AlgorithmVersion = AlgorithmVersion.STRATEGY
