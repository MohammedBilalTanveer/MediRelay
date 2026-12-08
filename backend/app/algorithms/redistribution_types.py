"""Input and result dataclasses for the pure redistribution algorithm."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.algorithms.enums import (
    AlgorithmVersion,
    CandidateStatus,
    DataQualityStatus,
    FacilityStatus,
    ReasonCode,
    RouteStatus,
    StorageRequirement,
)
from app.algorithms.types import (
    BatchState,
    ConsumptionRecord,
    DomainWarning,
    InboundEvent,
    SupplierOption,
)


@dataclass(frozen=True, slots=True)
class FacilityInfo:
    facility_id: str
    code: str
    status: FacilityStatus
    has_cold_chain_storage: bool


@dataclass(frozen=True, slots=True)
class RouteInfo:
    route_id: str
    transit_days: int
    cold_chain_capable: bool
    status: RouteStatus


@dataclass(frozen=True, slots=True)
class MedicineInfo:
    medicine_id: str
    storage_requirement: StorageRequirement
    presentation_verified: bool = True


@dataclass(frozen=True, slots=True)
class PairData:
    """All algorithm inputs of one (facility, medicine) pair."""

    batches: tuple[BatchState, ...] = ()
    consumption: tuple[ConsumptionRecord, ...] = ()
    inbound: tuple[InboundEvent, ...] = ()
    supplier_options: tuple[SupplierOption, ...] = ()


@dataclass(frozen=True, slots=True)
class DonorInput:
    facility: FacilityInfo
    route: RouteInfo | None
    data: PairData


@dataclass(frozen=True, slots=True)
class RecipientInput:
    facility: FacilityInfo
    route: RouteInfo | None
    data: PairData


@dataclass(frozen=True, slots=True)
class BatchAllocation:
    batch_id: str
    batch_number: str
    expires_on: date
    available_quantity: int
    absorbable_units: int
    quantity: int


@dataclass(frozen=True, slots=True)
class DonorCandidate:
    donor: FacilityInfo
    status: CandidateStatus
    is_preventive: bool
    transfer_quantity: int
    route: RouteInfo | None
    estimated_transport_days: int | None
    estimated_arrival_date: date | None
    batches: tuple[BatchAllocation, ...]
    donor_usable_available_before: int
    donor_protected_quantity: int | None
    donor_surplus: int
    donor_usable_available_after: int
    units_rescued_from_expiry: int
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]


@dataclass(frozen=True, slots=True)
class RecipientSummary:
    facility: FacilityInfo
    usable_available_quantity: int
    adjusted_adc: Decimal | None
    projected_stockout_date: date | None
    recipient_gap: int
    horizon_days: int
    data_quality_status: DataQualityStatus


@dataclass(frozen=True, slots=True)
class RedistributionResult:
    as_of: date
    recipient: RecipientSummary
    candidates: tuple[DonorCandidate, ...]
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]
    algorithm_version: AlgorithmVersion = AlgorithmVersion.REDISTRIBUTION


@dataclass(frozen=True, slots=True)
class RecipientCandidate:
    """R8 row: one possible recipient for one at-risk donor batch."""

    recipient: FacilityInfo
    status: CandidateStatus
    is_preventive: bool
    transfer_quantity: int
    estimated_arrival_date: date | None
    absorbable_units: int
    recipient_gap: int
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]


@dataclass(frozen=True, slots=True)
class RecipientOptionsResult:
    as_of: date
    batch_id: str
    candidates: tuple[RecipientCandidate, ...]
    warnings: tuple[DomainWarning, ...]
    algorithm_version: AlgorithmVersion = AlgorithmVersion.REDISTRIBUTION
