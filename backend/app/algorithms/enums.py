"""Canonical enums (DOMAIN_RULES §1, §18). Lead-owned shared vocabulary.

Pure algorithms, ORM models, Pydantic schemas and `frontend/src/types/api.ts` all use these
exact values. `tests/unit/test_contract_enums.py` checks them against docs/DOMAIN_RULES.md.
"""

from __future__ import annotations

from enum import StrEnum


class AlgorithmVersion(StrEnum):
    """Versions of each engine. The demand baseline (F1-F8) shares the FORECAST version."""

    PROJECTION = "projection-1.0.0"
    FORECAST = "forecast-baseline-1.0.0"
    EXPIRY = "fefo-projection-1.0.0"
    REDISTRIBUTION = "redistribution-1.0.0"
    STRATEGY = "strategy-baseline-1.0.0"
    PROCUREMENT = "procurement-1.0.0"
    SCENARIO = "scenario-1.0.0"
    ANOMALY = "anomaly-mad-1.0.0"
    BACKTEST = "backtest-rolling-1.0.0"
    EQUITY = "equity-diagnostic-1.0.0"
    ASSISTANT = "assistant-1.0.0"
    CONSUMPTION_TREND = "consumption-trend-1.0.0"


class ActorType(StrEnum):
    """Static demo audit attribution (D-044). Never a verified identity."""

    DEMO_OPERATOR = "demo_operator"
    SYSTEM = "system"
    SEED = "seed"


class CreatedSource(StrEnum):
    """Where a proposal or scenario run originated (D-044)."""

    DEMO_UI = "demo_ui"
    ASSISTANT_READ_ONLY = "assistant_read_only"
    SEED = "seed"


class FacilityType(StrEnum):
    REGIONAL_HOSPITAL = "regional_hospital"
    DISTRICT_HOSPITAL = "district_hospital"
    COMMUNITY_HEALTH_CENTRE = "community_health_centre"
    PRIMARY_CLINIC = "primary_clinic"
    CENTRAL_STORE = "central_store"


class FacilityStatus(StrEnum):
    ACTIVE = "active"
    TEMPORARILY_CLOSED = "temporarily_closed"
    INACTIVE = "inactive"


class StorageRequirement(StrEnum):
    ROOM_TEMPERATURE = "room_temperature"
    COLD_CHAIN = "cold_chain"


class BatchStatus(StrEnum):
    AVAILABLE = "available"
    QUARANTINED = "quarantined"
    RECALLED = "recalled"
    DAMAGED = "damaged"
    BLOCKED = "blocked"


class ConsumptionDataStatus(StrEnum):
    OBSERVED = "observed"
    IMPUTED = "imputed"
    MISSING = "missing"


class SupplierStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class ShipmentStatus(StrEnum):
    PLANNED = "planned"
    CONFIRMED = "confirmed"
    DELAYED = "delayed"
    RECEIVED = "received"
    CANCELLED = "cancelled"


class RouteStatus(StrEnum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"


class ReservationStatus(StrEnum):
    ACTIVE = "active"
    RELEASED = "released"
    CONSUMED = "consumed"


class TransferStatus(StrEnum):
    DRAFT = "draft"
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    DISPATCHED_SIMULATED = "dispatched_simulated"
    RECEIVED_SIMULATED = "received_simulated"


class ProcurementStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    ORDERED_SIMULATED = "ordered_simulated"
    RECEIVED_SIMULATED = "received_simulated"


class MovementType(StrEnum):
    OPENING_BALANCE = "opening_balance"
    CONSUMPTION = "consumption"
    TRANSFER_DISPATCH = "transfer_dispatch"
    TRANSFER_RECEIPT = "transfer_receipt"
    PROCUREMENT_RECEIPT = "procurement_receipt"
    STOCK_CORRECTION = "stock_correction"
    EXPIRY_WRITE_OFF = "expiry_write_off"


class StockoutRiskLevel(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class DataQualityStatus(StrEnum):
    SUFFICIENT = "sufficient"
    LIMITED = "limited"
    INSUFFICIENT = "insufficient"


class ExpiryAssessmentStatus(StrEnum):
    ASSESSED = "assessed"
    EXPIRED = "expired"
    BLOCKED = "blocked"
    EXPIRY_UNKNOWN = "expiry_unknown"
    DEMAND_UNKNOWN = "demand_unknown"


class ExpiryRiskLevel(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ExpiryRecommendedAction(StrEnum):
    """E7: the inventory action an expiry row recommends (advice only; nothing is executed)."""

    KEEP_SEGREGATED = "keep_segregated"
    WRITE_OFF = "write_off"
    VERIFY_EXPIRY_DATE = "verify_expiry_date"
    REVIEW_DEMAND_DATA = "review_demand_data"
    FIND_RECIPIENT = "find_recipient"
    PREPARE_WRITE_OFF = "prepare_write_off"
    CONTINUE_FEFO_USE = "continue_fefo_use"


class CandidateStatus(StrEnum):
    FEASIBLE = "feasible"
    REJECTED = "rejected"


class ProcurementRecommendationStatus(StrEnum):
    ORDER_RECOMMENDED = "order_recommended"
    NO_ORDER_NEEDED = "no_order_needed"
    NOT_COMPUTABLE = "not_computable"


class ScenarioEventType(StrEnum):
    DEMAND_SURGE = "demand_surge"
    SUPPLIER_DELAY = "supplier_delay"
    FACILITY_OUTAGE = "facility_outage"
    BATCH_RECALL = "batch_recall"
    ROUTE_DISRUPTION = "route_disruption"


class StrategyCode(StrEnum):
    A_SINGLE_DONOR = "A_SINGLE_DONOR"
    B_MULTI_DONOR = "B_MULTI_DONOR"
    C_TRANSFER_PLUS_PROCUREMENT = "C_TRANSFER_PLUS_PROCUREMENT"
    D_PROCUREMENT_ONLY = "D_PROCUREMENT_ONLY"


# --- Algorithm-internal enums (exposed in API responses where noted) ---


class AdcMethod(StrEnum):
    """F6 — method used to derive `adjusted_adc` (API `demand.method`)."""

    WEIGHTED_30_7 = "weighted_30_7"
    ADC_30_ONLY = "adc_30_only"
    ADC_7_ONLY = "adc_7_only"
    UNDEFINED = "undefined"


class InboundSourceType(StrEnum):
    SUPPLIER_SHIPMENT = "supplier_shipment"
    TRANSFER = "transfer"


class InboundClassification(StrEnum):
    """Q9-Q12 — only `confirmed` inbound is counted in baseline calculations."""

    CONFIRMED = "confirmed"
    CONDITIONAL = "conditional"
    PROPOSED = "proposed"
    OVERDUE = "overdue"


class ReasonCode(StrEnum):
    """DOMAIN_RULES §18 registry. Never emit a code that is not listed here."""

    # Demand
    INSUFFICIENT_DEMAND_HISTORY = "INSUFFICIENT_DEMAND_HISTORY"
    ZERO_OBSERVED_DEMAND = "ZERO_OBSERVED_DEMAND"
    NO_VALID_POSITIVE_DEMAND_BASELINE = "NO_VALID_POSITIVE_DEMAND_BASELINE"
    SHORT_WINDOW_INSUFFICIENT = "SHORT_WINDOW_INSUFFICIENT"
    MEDIUM_WINDOW_INSUFFICIENT = "MEDIUM_WINDOW_INSUFFICIENT"
    DUPLICATE_OBSERVATIONS_EXCLUDED = "DUPLICATE_OBSERVATIONS_EXCLUDED"
    IMPUTED_DAYS_EXCLUDED = "IMPUTED_DAYS_EXCLUDED"
    # Forecast
    STOCKOUT_WITHIN_CRITICAL_WINDOW = "STOCKOUT_WITHIN_CRITICAL_WINDOW"
    STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE = "STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE"
    STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER = "STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER"
    STOCKOUT_WITHIN_HORIZON = "STOCKOUT_WITHIN_HORIZON"
    BELOW_REORDER_POINT = "BELOW_REORDER_POINT"
    NO_STOCKOUT_WITHIN_HORIZON = "NO_STOCKOUT_WITHIN_HORIZON"
    ZERO_USABLE_STOCK = "ZERO_USABLE_STOCK"
    LEAD_TIME_UNKNOWN = "LEAD_TIME_UNKNOWN"
    INBOUND_OVERDUE = "INBOUND_OVERDUE"
    CONFIRMED_INBOUND_APPLIED = "CONFIRMED_INBOUND_APPLIED"
    # Batch / expiry
    BATCH_EXPIRED = "BATCH_EXPIRED"
    BATCH_RECALLED = "BATCH_RECALLED"
    BATCH_QUARANTINED = "BATCH_QUARANTINED"
    BATCH_DAMAGED = "BATCH_DAMAGED"
    BATCH_BLOCKED = "BATCH_BLOCKED"
    EXPIRY_DATE_MISSING = "EXPIRY_DATE_MISSING"
    PROJECTED_RESIDUAL_AT_EXPIRY = "PROJECTED_RESIDUAL_AT_EXPIRY"
    NO_PROJECTED_RESIDUAL = "NO_PROJECTED_RESIDUAL"
    # Redistribution
    MEDICINE_PRESENTATION_MISMATCH = "MEDICINE_PRESENTATION_MISMATCH"
    DONOR_PROTECTED_STOCK_BREACH = "DONOR_PROTECTED_STOCK_BREACH"
    NO_ELIGIBLE_BATCH = "NO_ELIGIBLE_BATCH"
    BATCH_EXPIRES_BEFORE_ARRIVAL = "BATCH_EXPIRES_BEFORE_ARRIVAL"
    RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY = "RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY"
    TRANSPORT_EXCEEDS_SHORTAGE_WINDOW = "TRANSPORT_EXCEEDS_SHORTAGE_WINDOW"
    STORAGE_REQUIREMENT_UNSUPPORTED = "STORAGE_REQUIREMENT_UNSUPPORTED"
    DONOR_CLOSED_OR_INACTIVE = "DONOR_CLOSED_OR_INACTIVE"
    INSUFFICIENT_TRANSFERABLE_QUANTITY = "INSUFFICIENT_TRANSFERABLE_QUANTITY"
    STOCK_ALREADY_RESERVED = "STOCK_ALREADY_RESERVED"
    DATA_INSUFFICIENT = "DATA_INSUFFICIENT"
    NO_TRANSPORT_ROUTE = "NO_TRANSPORT_ROUTE"
    TRANSPORT_ROUTE_UNAVAILABLE = "TRANSPORT_ROUTE_UNAVAILABLE"
    NO_RECIPIENT_GAP = "NO_RECIPIENT_GAP"
    PARTIAL_COVERAGE = "PARTIAL_COVERAGE"
    # Procurement
    SUPPLIER_PACK_DATA_UNAVAILABLE = "SUPPLIER_PACK_DATA_UNAVAILABLE"
    PROCUREMENT_CANNOT_ARRIVE_BEFORE_STOCKOUT = "PROCUREMENT_CANNOT_ARRIVE_BEFORE_STOCKOUT"
    PACK_ROUNDING_APPLIED = "PACK_ROUNDING_APPLIED"
    MOQ_APPLIED = "MOQ_APPLIED"
    QUANTITY_DIFFERS_FROM_RECOMMENDATION = "QUANTITY_DIFFERS_FROM_RECOMMENDATION"
    # Anomaly / backtest / equity (A, BT, EQ rules)
    DEMAND_SPIKE = "DEMAND_SPIKE"
    DEMAND_DROP = "DEMAND_DROP"
    ANOMALY_BASELINE_INSUFFICIENT = "ANOMALY_BASELINE_INSUFFICIENT"
    BACKTEST_INSUFFICIENT_HISTORY = "BACKTEST_INSUFFICIENT_HISTORY"
    UNDERSERVED_FACILITY = "UNDERSERVED_FACILITY"
