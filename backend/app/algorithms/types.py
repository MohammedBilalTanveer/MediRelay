"""Frozen input/output types for the pure domain algorithms (lead-owned contract).

Algorithms import only the standard library, `app.algorithms.enums` and this module.
Rule IDs (F5, Q9, …) refer to docs/DOMAIN_RULES.md. Quantities are `int` base units (C1);
rates and projected quantities are `Decimal` (C2). All IDs are opaque strings.

Scope: shared vocabulary, WA-1 (demand, projection, forecast) and WA-2 (expiry). Result types
for redistribution, procurement and strategies are added by the lead before WA-3/WA-4 start.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.algorithms.enums import (
    AdcMethod,
    AlgorithmVersion,
    BatchStatus,
    ConsumptionDataStatus,
    DataQualityStatus,
    ExpiryAssessmentStatus,
    ExpiryRecommendedAction,
    ExpiryRiskLevel,
    InboundClassification,
    InboundSourceType,
    ReasonCode,
    ShipmentStatus,
    StockoutRiskLevel,
    TransferStatus,
)

# ---------------------------------------------------------------------------
# Policy (DOMAIN_RULES §19)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Policy:
    adc_weight_30: Decimal = Decimal("0.7")
    adc_weight_7: Decimal = Decimal("0.3")
    min_observed_days_7: int = 5
    min_observed_days_30: int = 20
    min_observed_days_90: int = 60
    sufficient_completeness_30: Decimal = Decimal("0.9")
    use_imputed_in_adc: bool = False
    safety_buffer_days: int = 7
    critical_window_days: int = 7
    forecast_horizon_days: int = 30
    unknown_lead_time_days: int = 30
    review_period_days: int = 7
    receiving_buffer_days: int = 7
    dispatch_handling_days: int = 1
    expiry_high_risk_days: int = 30
    expiry_window_days: int = 90
    redistribution_horizon_days: int = 30
    lock_timeout_ms: int = 5000
    max_scenario_events: int = 5

    def __post_init__(self) -> None:
        if self.adc_weight_30 + self.adc_weight_7 != Decimal("1"):
            raise ValueError("adc_weight_30 + adc_weight_7 must equal 1")
        if min(self.adc_weight_30, self.adc_weight_7) < 0:
            raise ValueError("ADC weights must be non-negative")
        if not Decimal("0") <= self.sufficient_completeness_30 <= Decimal("1"):
            raise ValueError("sufficient_completeness_30 must be within [0, 1]")
        for name in (
            "min_observed_days_7",
            "min_observed_days_30",
            "min_observed_days_90",
            "safety_buffer_days",
            "critical_window_days",
            "forecast_horizon_days",
            "unknown_lead_time_days",
            "review_period_days",
            "receiving_buffer_days",
            "dispatch_handling_days",
            "expiry_high_risk_days",
            "expiry_window_days",
            "redistribution_horizon_days",
            "lock_timeout_ms",
            "max_scenario_events",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be non-negative")
        if self.min_observed_days_7 > 7 or self.min_observed_days_30 > 30:
            raise ValueError("minimum observed days cannot exceed the window length")
        if self.min_observed_days_90 > 90:
            raise ValueError("minimum observed days cannot exceed the window length")


# ---------------------------------------------------------------------------
# Shared value objects
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DomainWarning:
    """A warning surfaced in `meta.warnings` (`{code, message}`)."""

    code: ReasonCode
    message: str


@dataclass(frozen=True, slots=True)
class ConsumptionRecord:
    """One stored daily consumption row (F2). Absent dates are simply not passed in."""

    day: date
    quantity: int | None
    data_status: ConsumptionDataStatus

    def __post_init__(self) -> None:
        if self.data_status is ConsumptionDataStatus.MISSING:
            if self.quantity is not None:
                raise ValueError("a 'missing' record must not carry a quantity")
            return
        if self.quantity is None:
            raise ValueError("observed/imputed records require a quantity")
        if self.quantity < 0:
            raise ValueError("consumption quantity cannot be negative (F4)")


@dataclass(frozen=True, slots=True)
class BatchState:
    """Current state of one inventory batch at one facility for one medicine."""

    batch_id: str
    batch_number: str
    expires_on: date | None
    on_hand: int
    reserved: int
    status: BatchStatus
    manufactured_on: date | None = None

    def __post_init__(self) -> None:
        if self.on_hand < 0:
            raise ValueError("on_hand cannot be negative")
        if not 0 <= self.reserved <= self.on_hand:
            raise ValueError("reserved must satisfy 0 <= reserved <= on_hand (B3)")

    @property
    def available(self) -> int:
        """B3 — units not committed to approved outgoing transfers."""
        return self.on_hand - self.reserved


@dataclass(frozen=True, slots=True)
class InboundEvent:
    """A supplier shipment or one batch line of a transfer heading to the facility.

    Exactly one of `shipment_status` / `transfer_status` is set, matching `source_type`.
    `expires_on`/`lot_key` are known for transfer lines and unknown for supplier shipments.
    """

    source_type: InboundSourceType
    source_id: str
    reference_code: str
    quantity: int
    expected_arrival_date: date
    shipment_status: ShipmentStatus | None = None
    transfer_status: TransferStatus | None = None
    expires_on: date | None = None
    lot_key: str | None = None

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("inbound quantity must be positive")
        if self.source_type is InboundSourceType.SUPPLIER_SHIPMENT:
            if self.shipment_status is None or self.transfer_status is not None:
                raise ValueError("supplier shipments require shipment_status only")
        elif self.transfer_status is None or self.shipment_status is not None:
            raise ValueError("transfers require transfer_status only")


@dataclass(frozen=True, slots=True)
class ClassifiedInbound:
    """Q9-Q12 classification of an inbound event as of a business date."""

    event: InboundEvent
    classification: InboundClassification
    counted: bool
    reason_codes: tuple[ReasonCode, ...] = ()


@dataclass(frozen=True, slots=True)
class SupplierOption:
    """One `supplier_lead_times` row joined with supplier status (L1)."""

    supplier_id: str
    supplier_code: str
    supplier_active: bool
    lead_time_days: int
    effective_from: date
    effective_to: date | None = None
    minimum_order_quantity: int | None = None
    pack_size: int | None = None

    def __post_init__(self) -> None:
        if self.lead_time_days <= 0:
            raise ValueError("lead_time_days must be positive")
        if self.pack_size is not None and self.pack_size <= 0:
            raise ValueError("pack_size must be positive when present")
        if self.minimum_order_quantity is not None and self.minimum_order_quantity < 0:
            raise ValueError("minimum_order_quantity cannot be negative")


@dataclass(frozen=True, slots=True)
class QuantityBreakdown:
    """Q1-Q5 for one facility + medicine on a business date."""

    on_hand_total: int
    usable_quantity: int
    reserved_quantity: int
    usable_available_quantity: int
    blocked_quantity: int
    expired_quantity: int


# ---------------------------------------------------------------------------
# Demand baseline (F1-F8)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class WindowStats:
    window_days: int
    observed_days: int
    imputed_days: int
    missing_days: int
    duplicate_days: int
    observed_quantity: int
    completeness: Decimal
    adc: Decimal | None


@dataclass(frozen=True, slots=True)
class DemandBaseline:
    as_of: date
    window_7: WindowStats
    window_30: WindowStats
    window_90: WindowStats
    adjusted_adc: Decimal | None
    method: AdcMethod
    data_quality_status: DataQualityStatus
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]
    algorithm_version: AlgorithmVersion = AlgorithmVersion.FORECAST


# ---------------------------------------------------------------------------
# Inventory projection (§6)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Lot:
    """A quantity of one medicine with one expiry, consumed FEFO by the projection."""

    lot_key: str
    units: int
    expires_on: date | None

    def __post_init__(self) -> None:
        if self.units < 0:
            raise ValueError("lot units cannot be negative")


@dataclass(frozen=True, slots=True)
class Arrival:
    """A lot that becomes available at the start of `arrival_date` (C6)."""

    arrival_date: date
    lot: Lot


@dataclass(frozen=True, slots=True)
class ProjectionDay:
    day: date
    opening_available: Decimal
    arrivals: Decimal
    expired: Decimal
    consumed: Decimal
    unmet: Decimal
    closing_available: Decimal


@dataclass(frozen=True, slots=True)
class LotOutcome:
    lot_key: str
    expires_on: date | None
    arrival_date: date | None  # None for lots on hand at as_of
    initial_units: int
    consumed: Decimal
    expired_residual: Decimal
    expired_on: date | None
    remaining_at_horizon_end: Decimal


@dataclass(frozen=True, slots=True)
class ProjectionResult:
    as_of: date
    horizon_days: int
    daily_demand: Decimal
    days: tuple[ProjectionDay, ...]
    lots: tuple[LotOutcome, ...]
    stockout_date: date | None
    total_unmet: Decimal
    total_expired_residual: Decimal
    algorithm_version: AlgorithmVersion = AlgorithmVersion.PROJECTION


# ---------------------------------------------------------------------------
# Stockout forecast (S1-S6)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StockoutForecast:
    as_of: date
    horizon_days: int
    effective_horizon_days: int
    quantities: QuantityBreakdown
    demand: DemandBaseline
    projection: ProjectionResult | None  # None when adjusted_adc is undefined (P3)
    inbound: tuple[ClassifiedInbound, ...]
    days_of_cover: Decimal | None
    projected_stockout_date: date | None
    days_until_stockout: int | None
    reorder_point: int | None
    lead_time_days: int | None
    lead_time_known: bool
    safety_buffer_days: int
    risk_level: StockoutRiskLevel
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]
    algorithm_version: AlgorithmVersion = AlgorithmVersion.FORECAST


# ---------------------------------------------------------------------------
# Expiry intelligence (E1-E6) - ticket WA-2
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BatchExpiryAssessment:
    """E2/E3/E4 for one listed batch. Quantities are int base units (floor per C3)."""

    batch_id: str
    batch_number: str
    status: BatchStatus
    expires_on: date | None
    days_to_expiry: int | None  # (expires_on - as_of).days; <= 0 when already expired
    on_hand: int
    reserved: int
    available: int
    projected_consumed_before_expiry: int | None  # None unless assessed
    projected_residual_at_expiry: int | None  # expired: on_hand; demand_unknown: None
    assessment_status: ExpiryAssessmentStatus
    risk_level: ExpiryRiskLevel | None  # assessed batches only
    is_write_off_candidate: bool  # E3 expired
    recommended_action: ExpiryRecommendedAction  # E7
    reason_codes: tuple[ReasonCode, ...]


@dataclass(frozen=True, slots=True)
class ExpiryAssessment:
    """Expiry exposure for one facility + medicine (fefo-projection-1.0.0)."""

    as_of: date
    window_days: int
    demand: DemandBaseline
    projection: ProjectionResult | None  # None when adjusted_adc is undefined (P3)
    batches: tuple[BatchExpiryAssessment, ...]  # E1 listing, ordered by (expires_on, number)
    total_projected_residual: int | None  # sum over assessed batches; None if demand unknown
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]
    algorithm_version: AlgorithmVersion = AlgorithmVersion.EXPIRY
