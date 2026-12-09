"""Batch status changes (I4, B5, D-045): audited, recalled batches never return to available."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.algorithms.enums import BatchStatus, ReservationStatus
from app.algorithms.types import Policy
from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import ConflictError, NotFoundError
from app.models import StockReservation
from app.services.audit import write_audit
from app.services.locking import lock_batches_by_id, write_transaction


def change_batch_status(
    session: Session,
    clock: Clock,
    policy: Policy,
    batch_id: uuid.UUID,
    new_status: BatchStatus,
    reason: str,
    actor: ActorContext,
) -> None:
    """Change a batch status.

    Active reservations are left untouched (reservation counts are only audited, I3): a
    non-available batch drops out of usable quantity immediately (B5) and its approved
    transfer can no longer be dispatched until it is cancelled (T6).
    """
    with write_transaction(session, policy):
        batches = lock_batches_by_id(session, [batch_id])
        if not batches:
            raise NotFoundError("Batch not found.")
        batch = batches[0]
        current = BatchStatus(batch.status)
        if current is new_status:
            raise ConflictError(
                f"Batch is already '{current.value}'.",
                details={"current_status": current.value, "requested_status": new_status.value},
            )
        if current is BatchStatus.RECALLED and new_status is BatchStatus.AVAILABLE:
            raise ConflictError(
                "A recalled batch can never return to available (I4, D-045).",
                details={"current_status": current.value, "requested_status": new_status.value},
            )
        active = int(
            session.scalar(
                select(func.count())
                .select_from(StockReservation)
                .where(
                    StockReservation.inventory_batch_id == batch.id,
                    StockReservation.status == ReservationStatus.ACTIVE.value,
                )
            )
            or 0
        )
        batch.status = new_status.value
        write_audit(
            session,
            clock,
            action="BATCH_STATUS_CHANGED",
            entity_type="inventory_batch",
            entity_id=batch.id,
            before={"status": current.value, "reserved_quantity": batch.reserved_quantity},
            after={
                "status": new_status.value,
                "reserved_quantity": batch.reserved_quantity,
                "active_reservations": active,
            },
            reason=reason,
            actor=actor,
            scope_facility_ids={batch.facility_id},
        )
