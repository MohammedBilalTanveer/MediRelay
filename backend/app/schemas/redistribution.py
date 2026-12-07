"""Redistribution shapes (API_CONTRACT §3.10): options and recipient-options."""

from __future__ import annotations

import uuid
from datetime import date

from app.algorithms.enums import CandidateStatus
from app.schemas.common import ApiModel
from app.schemas.inventory import BatchRow
from app.schemas.refs import AnalyticsMeta, FacilityRef, MedicineRef, WarningItem


class RecipientSummaryOut(ApiModel):
    facility: FacilityRef
    medicine: MedicineRef
    usable_available_quantity: int
    adjusted_adc: float | None
    projected_stockout_date: date | None
    recipient_gap: int
    horizon_days: int


class CandidateBatch(ApiModel):
    batch_id: uuid.UUID
    batch_number: str
    expires_on: date
    available_quantity: int
    absorbable_units: int
    quantity: int


class DonorCandidateOut(ApiModel):
    donor: FacilityRef
    status: CandidateStatus
    is_preventive: bool
    transfer_quantity: int
    route_id: uuid.UUID | None
    estimated_transport_days: int | None
    estimated_arrival_date: date | None
    batches: list[CandidateBatch]
    donor_usable_available_before: int
    donor_protected_quantity: int | None
    donor_surplus: int
    donor_usable_available_after: int
    units_rescued_from_expiry: int
    reason_codes: list[str]
    warnings: list[WarningItem]


class RedistributionOptions(ApiModel):
    meta: AnalyticsMeta
    recipient: RecipientSummaryOut
    candidates: list[DonorCandidateOut]


class RecipientCandidateOut(ApiModel):
    recipient: FacilityRef
    status: CandidateStatus
    is_preventive: bool
    transfer_quantity: int
    estimated_arrival_date: date | None
    absorbable_units: int
    recipient_gap: int
    reason_codes: list[str]


class RecipientOptions(ApiModel):
    meta: AnalyticsMeta
    batch: BatchRow
    candidates: list[RecipientCandidateOut]
