"""Workflow shapes (API_CONTRACT §3.6 status, §3.11 transfers, §3.12 procurement, §3.17 reset)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints

from app.algorithms.enums import BatchStatus, CreatedSource, ProcurementStatus, TransferStatus
from app.schemas.common import ApiModel
from app.schemas.dashboard import AuditLogEntry
from app.schemas.inventory import Reservation
from app.schemas.procurement import ProcurementRecommendationOut, SupplierRef
from app.schemas.refs import FacilityRef, MedicineRef

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class ReasonBody(ApiModel):
    reason: Reason


class CommentBody(ApiModel):
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class EmptyBody(ApiModel):
    """`{}` bodies of dispatch/receive/order actions (an absent body is also accepted)."""


# --- transfers ----------------------------------------------------------------------------


class TransferItemIn(ApiModel):
    inventory_batch_id: uuid.UUID
    quantity: int = Field(ge=1)


class TransferCreate(ApiModel):
    donor_facility_id: uuid.UUID
    recipient_facility_id: uuid.UUID
    medicine_id: uuid.UUID
    horizon_days: int | None = Field(default=None, ge=7, le=90)
    items: list[TransferItemIn] = Field(min_length=1, max_length=10)
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class TransferSummary(ApiModel):
    id: uuid.UUID
    proposal_code: str
    donor: FacilityRef
    recipient: FacilityRef
    medicine: MedicineRef
    status: TransferStatus
    proposed_quantity: int
    estimated_transport_days: int
    proposed_arrival_date: date
    expected_arrival_date: date | None
    created_source: CreatedSource
    created_at: datetime
    created_by_user_id: uuid.UUID | None = None
    reviewed_by_label: str | None
    reviewed_by_user_id: uuid.UUID | None = None
    reviewed_at: datetime | None
    dispatched_by_user_id: uuid.UUID | None = None
    received_by_user_id: uuid.UUID | None = None


class TransferItemOut(ApiModel):
    id: uuid.UUID
    inventory_batch_id: uuid.UUID
    batch_number: str
    quantity: int
    expiry_date_at_proposal: date


class Revalidation(ApiModel):
    checked_at: datetime
    passed: bool
    reason_codes: list[str]


class TransferDetail(TransferSummary):
    items: list[TransferItemOut]
    decision_summary: str
    # DonorCandidate for engine-created proposals (plus `horizon_days`); seeded history rows
    # carry a short synthetic note instead, so the shape is open.
    evidence: dict[str, Any]
    algorithm_version: str
    notes: str | None
    status_reason: str | None
    reservations: list[Reservation]
    history: list[AuditLogEntry]
    revalidation: Revalidation | None


# --- procurement --------------------------------------------------------------------------


class ProcurementCreate(ApiModel):
    facility_id: uuid.UUID
    medicine_id: uuid.UUID
    quantity: int = Field(ge=1)
    supplier_id: uuid.UUID | None = None
    justification: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None
    ) = None


class ProcurementReceive(ApiModel):
    batch_number: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
    ]
    expires_on: date
    manufactured_on: date | None = None


class ProcurementProposalOut(ApiModel):
    id: uuid.UUID
    proposal_code: str
    facility: FacilityRef
    medicine: MedicineRef
    status: ProcurementStatus
    requested_quantity: int
    recommended_quantity: int | None
    supplier: SupplierRef | None
    estimated_lead_time_days: int | None
    reason_summary: str
    evidence: ProcurementRecommendationOut | dict[str, Any]
    shipment_id: uuid.UUID | None
    created_source: CreatedSource
    created_at: datetime
    created_by_user_id: uuid.UUID | None = None
    reviewed_by_label: str | None
    reviewed_by_user_id: uuid.UUID | None = None
    reviewed_at: datetime | None
    ordered_by_user_id: uuid.UUID | None = None
    received_by_user_id: uuid.UUID | None = None
    status_reason: str | None
    history: list[AuditLogEntry]


# --- batch status / reset -----------------------------------------------------------------


class BatchStatusBody(ApiModel):
    status: BatchStatus
    reason: Reason


class ResetBody(ApiModel):
    confirm: Literal["RESET_DEMO_DATA"]


class ResetResponse(ApiModel):
    reset_at: datetime
    business_date: date
    message: str
