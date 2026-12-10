"""Review decisions on a transfer proposal: approve, reject and cancel (T1-T5).

Approval reserves donor stock; cancelling an approved transfer releases it. Every change runs
in `write_transaction` (SET LOCAL lock_timeout, one commit).
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.algorithms.enums import (
    ReservationStatus,
    TransferStatus,
)
from app.algorithms.types import Policy
from app.core.actors import ActorContext, require_independent_reviewer
from app.core.clock import Clock
from app.core.errors import (
    ConflictError,
)
from app.models import (
    StockReservation,
)
from app.services.audit import write_audit
from app.services.locking import lock_batches, write_transaction
from app.services.transfers.common import (
    active_reservations,
    audit_state,
    lock_proposal,
    require_status,
)
from app.services.transfers.constants import RESERVATION_ENTITY_TYPE, TRANSFER_ENTITY_TYPE
from app.services.transfers.validation import (
    validate_stored_transfer,
)


def approve_transfer(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    comment: str | None,
    actor: ActorContext,
) -> None:
    as_of = clock.today()
    with write_transaction(session, policy):
        p = lock_proposal(session, proposal_id)
        require_status(p, (TransferStatus.PROPOSED,), "approve")
        require_independent_reviewer(p.created_by_user_id, actor, "transfer")
        batches = {
            b.id: b
            for b in lock_batches(
                session, facility_id=p.donor_facility_id, medicine_id=p.medicine_id
            )
        }
        v = validate_stored_transfer(session, as_of, policy, p)
        if not v.passed:
            raise ConflictError(
                "Revalidation on current data failed; the proposal was not approved.",
                code="REVALIDATION_FAILED",
                details=v.error_details(),
            )
        before = audit_state(p)
        now = clock.now()
        created: list[StockReservation] = []
        for item in p.items:
            batch = batches[item.inventory_batch_id]
            batch.reserved_quantity += item.quantity
            reservation = StockReservation(
                id=uuid.uuid4(),
                inventory_batch_id=batch.id,
                transfer_proposal_id=p.id,
                quantity=item.quantity,
                status=ReservationStatus.ACTIVE.value,
                created_at=now,
            )
            session.add(reservation)
            created.append(reservation)
        p.status = TransferStatus.APPROVED.value
        p.reviewed_by_label = actor.label
        p.reviewed_by_user_id = actor.user_id
        p.reviewed_at = now
        write_audit(
            session,
            clock,
            action="TRANSFER_APPROVED",
            entity_type=TRANSFER_ENTITY_TYPE,
            entity_id=p.id,
            before=before,
            after={**audit_state(p), "reserved_quantity": p.proposed_quantity},
            reason=comment or None,
            actor=actor,
            scope_facility_ids={p.donor_facility_id, p.recipient_facility_id},
        )
        for r in created:
            write_audit(
                session,
                clock,
                action="RESERVATION_CREATED",
                entity_type=RESERVATION_ENTITY_TYPE,
                entity_id=r.id,
                before=None,
                after={
                    "status": ReservationStatus.ACTIVE.value,
                    "quantity": r.quantity,
                    "inventory_batch_id": str(r.inventory_batch_id),
                    "transfer_proposal_id": str(p.id),
                },
                actor=actor,
                scope_facility_ids={p.donor_facility_id, p.recipient_facility_id},
            )


def reject_transfer(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    reason: str,
    actor: ActorContext,
) -> None:
    with write_transaction(session, policy):
        p = lock_proposal(session, proposal_id)
        require_status(p, (TransferStatus.PROPOSED,), "reject")
        require_independent_reviewer(p.created_by_user_id, actor, "transfer")
        before = audit_state(p)
        p.status = TransferStatus.REJECTED.value
        p.status_reason = reason
        p.reviewed_by_label = actor.label
        p.reviewed_by_user_id = actor.user_id
        p.reviewed_at = clock.now()
        write_audit(
            session,
            clock,
            action="TRANSFER_REJECTED",
            entity_type=TRANSFER_ENTITY_TYPE,
            entity_id=p.id,
            before=before,
            after=audit_state(p),
            reason=reason,
            actor=actor,
            scope_facility_ids={p.donor_facility_id, p.recipient_facility_id},
        )


def cancel_transfer(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    reason: str,
    actor: ActorContext,
) -> None:
    with write_transaction(session, policy):
        p = lock_proposal(session, proposal_id)
        require_status(p, (TransferStatus.PROPOSED, TransferStatus.APPROVED), "cancel")
        before = audit_state(p)
        released: list[StockReservation] = []
        if p.status == TransferStatus.APPROVED.value:
            now = clock.now()
            batches = {
                b.id: b
                for b in lock_batches(
                    session, facility_id=p.donor_facility_id, medicine_id=p.medicine_id
                )
            }
            for r in active_reservations(session, p.id):
                batches[r.inventory_batch_id].reserved_quantity -= r.quantity
                r.status = ReservationStatus.RELEASED.value
                r.released_at = now
                released.append(r)
        p.status = TransferStatus.CANCELLED.value
        p.status_reason = reason
        write_audit(
            session,
            clock,
            action="TRANSFER_CANCELLED",
            entity_type=TRANSFER_ENTITY_TYPE,
            entity_id=p.id,
            before=before,
            after=audit_state(p),
            reason=reason,
            actor=actor,
            scope_facility_ids={p.donor_facility_id, p.recipient_facility_id},
        )
        for r in released:
            write_audit(
                session,
                clock,
                action="RESERVATION_RELEASED",
                entity_type=RESERVATION_ENTITY_TYPE,
                entity_id=r.id,
                before={"status": ReservationStatus.ACTIVE.value, "quantity": r.quantity},
                after={"status": ReservationStatus.RELEASED.value, "quantity": r.quantity},
                reason=reason,
                actor=actor,
                scope_facility_ids={p.donor_facility_id, p.recipient_facility_id},
            )
