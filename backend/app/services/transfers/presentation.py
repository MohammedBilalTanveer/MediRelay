"""Transfer summary and detail response construction."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.orm import Session

from app.algorithms.enums import CreatedSource, ReservationStatus, TransferStatus
from app.algorithms.types import Policy
from app.core.clock import Clock
from app.core.errors import NotFoundError
from app.models import AuditLog, InventoryBatch, StockReservation, TransferProposal
from app.schemas.inventory import Reservation
from app.schemas.refs import FacilityRef, MedicineRef
from app.schemas.workflow import Revalidation, TransferDetail, TransferItemOut, TransferSummary
from app.services.audit import audit_entry
from app.services.transfers.constants import RESERVATION_ENTITY_TYPE, TRANSFER_ENTITY_TYPE
from app.services.transfers.validation import validate_stored_transfer


def _summary(
    proposal: TransferProposal,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> dict[str, Any]:
    return {
        "id": proposal.id,
        "proposal_code": proposal.proposal_code,
        "donor": facilities[proposal.donor_facility_id],
        "recipient": facilities[proposal.recipient_facility_id],
        "medicine": medicines[proposal.medicine_id],
        "status": TransferStatus(proposal.status),
        "proposed_quantity": proposal.proposed_quantity,
        "estimated_transport_days": proposal.estimated_transport_days,
        "proposed_arrival_date": proposal.proposed_arrival_date,
        "expected_arrival_date": proposal.expected_arrival_date,
        "created_source": CreatedSource(proposal.created_source),
        "created_at": proposal.created_at,
        "created_by_user_id": proposal.created_by_user_id,
        "reviewed_by_label": proposal.reviewed_by_label,
        "reviewed_by_user_id": proposal.reviewed_by_user_id,
        "reviewed_at": proposal.reviewed_at,
        "dispatched_by_user_id": proposal.dispatched_by_user_id,
        "received_by_user_id": proposal.received_by_user_id,
    }


def transfer_summary(
    proposal: TransferProposal,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> TransferSummary:
    return TransferSummary(**_summary(proposal, facilities, medicines))


def transfer_detail(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    facilities: Mapping[uuid.UUID, FacilityRef],
    medicines: Mapping[uuid.UUID, MedicineRef],
) -> TransferDetail:
    proposal = session.get(TransferProposal, proposal_id, populate_existing=True)
    if proposal is None:
        raise NotFoundError("Transfer proposal not found.")
    batch_numbers = {
        batch.id: batch.batch_number
        for batch in session.scalars(
            select(InventoryBatch).where(
                InventoryBatch.id.in_([item.inventory_batch_id for item in proposal.items])
            )
        )
    }
    reservations = list(
        session.scalars(
            select(StockReservation)
            .where(StockReservation.transfer_proposal_id == proposal.id)
            .order_by(StockReservation.created_at, StockReservation.id)
        )
    )
    reservation_ids = [reservation.id for reservation in reservations]
    history_filter: ColumnElement[bool] = (AuditLog.entity_type == TRANSFER_ENTITY_TYPE) & (
        AuditLog.entity_id == proposal.id
    )
    if reservation_ids:
        history_filter = or_(
            history_filter,
            (AuditLog.entity_type == RESERVATION_ENTITY_TYPE)
            & AuditLog.entity_id.in_(reservation_ids),
        )
    history = session.scalars(
        select(AuditLog).where(history_filter).order_by(AuditLog.created_at, AuditLog.id)
    )
    revalidation: Revalidation | None = None
    if proposal.status in (TransferStatus.PROPOSED.value, TransferStatus.APPROVED.value):
        released = (
            {
                reservation.inventory_batch_id: reservation.quantity
                for reservation in reservations
                if reservation.status == ReservationStatus.ACTIVE
            }
            if proposal.status == TransferStatus.APPROVED.value
            else None
        )
        result = validate_stored_transfer(session, clock.today(), policy, proposal, released)
        revalidation = Revalidation(
            checked_at=clock.now(), passed=result.passed, reason_codes=result.reason_codes
        )
    return TransferDetail(
        **_summary(proposal, facilities, medicines),
        items=[
            TransferItemOut(
                id=item.id,
                inventory_batch_id=item.inventory_batch_id,
                batch_number=batch_numbers.get(item.inventory_batch_id, ""),
                quantity=item.quantity,
                expiry_date_at_proposal=item.expiry_date_at_proposal,
            )
            for item in proposal.items
        ],
        decision_summary=proposal.decision_summary,
        evidence=proposal.evidence,
        algorithm_version=proposal.algorithm_version,
        notes=proposal.notes,
        status_reason=proposal.status_reason,
        reservations=[
            Reservation(
                id=reservation.id,
                transfer_proposal_id=reservation.transfer_proposal_id,
                proposal_code=proposal.proposal_code,
                quantity=reservation.quantity,
                status=ReservationStatus(reservation.status),
                created_at=reservation.created_at,
                released_at=reservation.released_at,
            )
            for reservation in reservations
        ],
        history=[audit_entry(entry) for entry in history],
        revalidation=revalidation,
    )
