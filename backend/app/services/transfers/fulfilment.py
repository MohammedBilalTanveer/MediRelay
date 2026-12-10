"""Simulated fulfilment of an approved transfer: dispatch and receipt (T6-T8).

Dispatch revalidates every reserved batch, then moves stock out of the donor; receipt books it
into the recipient, matching batches by number and expiry. Nothing physical moves.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import (
    BatchStatus,
    MovementType,
    ReasonCode,
    ReservationStatus,
    TransferStatus,
)
from app.algorithms.transfer_checks import FailedCheck, dispatch_item_check
from app.algorithms.types import Policy
from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.errors import (
    ConflictError,
)
from app.models import (
    InventoryBatch,
    StockReservation,
    TransferProposal,
    TransportRoute,
)
from app.services.audit import write_audit
from app.services.locking import lock_batches, write_transaction
from app.services.transfers.common import (
    active_reservations,
    audit_state,
    lock_proposal,
    record_movement,
    require_status,
)
from app.services.transfers.constants import RESERVATION_ENTITY_TYPE, TRANSFER_ENTITY_TYPE
from app.services.transfers.validation import (
    TransferValidation,
)


def _dispatch_failures(
    p: TransferProposal,
    batches: dict[uuid.UUID, InventoryBatch],
    reservations: dict[uuid.UUID, StockReservation],
    as_of: date,
) -> list[FailedCheck]:
    """T6/T8: every item batch still usable, reserved exactly once and holding its units."""
    failed: list[FailedCheck] = []
    for item in p.items:
        batch = batches[item.inventory_batch_id]
        reservation = reservations.get(item.inventory_batch_id)
        check = dispatch_item_check(
            batch_number=batch.batch_number,
            status=BatchStatus(batch.status),
            expires_on=batch.expires_on,
            on_hand=batch.on_hand_quantity,
            reserved=batch.reserved_quantity,
            item_quantity=item.quantity,
            reservation_quantity=reservation.quantity if reservation is not None else None,
            as_of=as_of,
        )
        if check is not None:
            failed.append(check)
    unexpected = reservations.keys() - {item.inventory_batch_id for item in p.items}
    failed.extend(
        FailedCheck(
            "reservation_unexpected",
            ReasonCode.STOCK_ALREADY_RESERVED,
            f"An active reservation on batch {batch_id} is not part of this proposal (T8).",
        )
        for batch_id in sorted(unexpected, key=str)
    )
    return failed


def dispatch_transfer(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    actor: ActorContext,
) -> None:
    as_of = clock.today()
    with write_transaction(session, policy):
        p = lock_proposal(session, proposal_id)
        require_status(p, (TransferStatus.APPROVED,), "dispatch")
        batches = {
            b.id: b
            for b in lock_batches(
                session, facility_id=p.donor_facility_id, medicine_id=p.medicine_id
            )
        }
        reservations = {r.inventory_batch_id: r for r in active_reservations(session, p.id)}
        failed = _dispatch_failures(p, batches, reservations, as_of)
        if failed:
            v = TransferValidation(tuple(failed), None, None, None, None, "")
            raise ConflictError(
                "Dispatch revalidation failed; the transfer stays approved.",
                code="REVALIDATION_FAILED",
                details=v.error_details(),
            )
        route = session.get(TransportRoute, p.route_id)
        if route is None:
            raise ConflictError("The proposal's transport route no longer exists.")
        before = audit_state(p)
        now = clock.now()
        for item in p.items:
            batch = batches[item.inventory_batch_id]
            batch.on_hand_quantity -= item.quantity
            batch.reserved_quantity -= item.quantity
            record_movement(
                session,
                clock,
                batch,
                MovementType.TRANSFER_DISPATCH,
                -item.quantity,
                p,
                as_of,
                actor,
            )
        p.status = TransferStatus.DISPATCHED_SIMULATED.value
        p.dispatched_at = now
        p.dispatched_by_user_id = actor.user_id
        p.expected_arrival_date = as_of + timedelta(days=route.transit_days)
        write_audit(
            session,
            clock,
            action="TRANSFER_DISPATCHED_SIMULATED",
            entity_type=TRANSFER_ENTITY_TYPE,
            entity_id=p.id,
            before=before,
            after={**audit_state(p), "expected_arrival_date": p.expected_arrival_date.isoformat()},
            actor=actor,
            scope_facility_ids={p.donor_facility_id, p.recipient_facility_id},
        )
        for r in reservations.values():
            r.status = ReservationStatus.CONSUMED.value
            r.released_at = now
            write_audit(
                session,
                clock,
                action="RESERVATION_CONSUMED",
                entity_type=RESERVATION_ENTITY_TYPE,
                entity_id=r.id,
                before={"status": ReservationStatus.ACTIVE.value, "quantity": r.quantity},
                after={"status": ReservationStatus.CONSUMED.value, "quantity": r.quantity},
                actor=actor,
                scope_facility_ids={p.donor_facility_id, p.recipient_facility_id},
            )


def receive_transfer(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    actor: ActorContext,
) -> None:
    as_of = clock.today()
    with write_transaction(session, policy):
        p = lock_proposal(session, proposal_id)
        require_status(p, (TransferStatus.DISPATCHED_SIMULATED,), "receive")
        donor_batches = {
            b.id: b
            for b in session.scalars(
                select(InventoryBatch).where(
                    InventoryBatch.id.in_([i.inventory_batch_id for i in p.items])
                )
            )
        }
        numbers = [donor_batches[i.inventory_batch_id].batch_number for i in p.items]
        existing = {
            b.batch_number: b
            for b in session.scalars(
                select(InventoryBatch)
                .where(
                    InventoryBatch.facility_id == p.recipient_facility_id,
                    InventoryBatch.medicine_id == p.medicine_id,
                    InventoryBatch.batch_number.in_(numbers),
                )
                .order_by(InventoryBatch.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        }
        for item in p.items:
            src = donor_batches[item.inventory_batch_id]
            match = existing.get(src.batch_number)
            if match is not None and match.expires_on != src.expires_on:
                raise ConflictError(
                    f"Recipient batch {src.batch_number} has a different expiry date (T7).",
                    code="BATCH_IDENTITY_CONFLICT",
                    details={"batch_number": src.batch_number},
                )
        before = audit_state(p)
        received: list[dict[str, Any]] = []
        for item in p.items:
            src = donor_batches[item.inventory_batch_id]
            target = existing.get(src.batch_number)
            if target is None:
                target = InventoryBatch(
                    id=uuid.uuid4(),
                    facility_id=p.recipient_facility_id,
                    medicine_id=p.medicine_id,
                    batch_number=src.batch_number,
                    manufactured_on=src.manufactured_on,
                    expires_on=src.expires_on,
                    on_hand_quantity=item.quantity,
                    reserved_quantity=0,
                    status=BatchStatus.AVAILABLE.value,
                    source_reference=p.proposal_code,
                )
                session.add(target)
                session.flush()
            else:
                target.on_hand_quantity += item.quantity
            record_movement(
                session,
                clock,
                target,
                MovementType.TRANSFER_RECEIPT,
                item.quantity,
                p,
                as_of,
                actor,
            )
            received.append({"inventory_batch_id": str(target.id), "quantity": item.quantity})
        p.status = TransferStatus.RECEIVED_SIMULATED.value
        p.received_at = clock.now()
        p.received_by_user_id = actor.user_id
        write_audit(
            session,
            clock,
            action="TRANSFER_RECEIVED_SIMULATED",
            entity_type=TRANSFER_ENTITY_TYPE,
            entity_id=p.id,
            before=before,
            after={**audit_state(p), "received": received},
            actor=actor,
            scope_facility_ids={p.donor_facility_id, p.recipient_facility_id},
        )
