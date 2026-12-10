"""Transfer state transitions and transaction helpers (DOMAIN_RULES T1-T8).

Locking order everywhere: proposal row first, then the donor's batch rows ordered by id.
All state changes run in `write_transaction` (SET LOCAL lock_timeout, one commit).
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
from app.core.actors import ActorContext, require_independent_reviewer
from app.core.clock import Clock
from app.core.errors import (
    ConflictError,
    NotFoundError,
)
from app.models import (
    InventoryBatch,
    InventoryMovement,
    StockReservation,
    TransferProposal,
    TransportRoute,
)
from app.services.audit import write_audit
from app.services.locking import lock_batches, write_transaction
from app.services.transfers.constants import RESERVATION_ENTITY_TYPE, TRANSFER_ENTITY_TYPE
from app.services.transfers.validation import (
    TransferValidation,
    validate_stored_transfer,
)

# --- helpers -----------------------------------------------------------------------------


def _lock_proposal(session: Session, proposal_id: uuid.UUID) -> TransferProposal:
    row = session.scalars(
        select(TransferProposal)
        .where(TransferProposal.id == proposal_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if row is None:
        raise NotFoundError("Transfer proposal not found.")
    return row


def _require(p: TransferProposal, allowed: tuple[TransferStatus, ...], action: str) -> None:
    if p.status not in {s.value for s in allowed}:
        raise ConflictError(
            f"Cannot {action} a transfer in status '{p.status}' (T1).",
            details={
                "current_status": p.status,
                "allowed_from": [s.value for s in allowed],
                "action": action,
            },
        )


def _active_reservations(session: Session, proposal_id: uuid.UUID) -> list[StockReservation]:
    return list(
        session.scalars(
            select(StockReservation)
            .where(
                StockReservation.transfer_proposal_id == proposal_id,
                StockReservation.status == ReservationStatus.ACTIVE.value,
            )
            .order_by(StockReservation.inventory_batch_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )


def _state(p: TransferProposal) -> dict[str, Any]:
    return {"status": p.status, "proposal_code": p.proposal_code}


def _movement(
    session: Session,
    clock: Clock,
    batch: InventoryBatch,
    kind: MovementType,
    delta: int,
    p: TransferProposal,
    as_of: date,
    actor: ActorContext,
) -> None:
    session.add(
        InventoryMovement(
            id=uuid.uuid4(),
            inventory_batch_id=batch.id,
            movement_type=kind.value,
            quantity_delta=delta,
            reference_type=TRANSFER_ENTITY_TYPE,
            reference_id=p.id,
            actor_label=actor.label,
            actor_user_id=actor.user_id,
            business_date=as_of,
            created_at=clock.now(),
        )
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


# --- transitions -------------------------------------------------------------------------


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
        p = _lock_proposal(session, proposal_id)
        _require(p, (TransferStatus.PROPOSED,), "approve")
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
        before = _state(p)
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
            after={**_state(p), "reserved_quantity": p.proposed_quantity},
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
        p = _lock_proposal(session, proposal_id)
        _require(p, (TransferStatus.PROPOSED,), "reject")
        require_independent_reviewer(p.created_by_user_id, actor, "transfer")
        before = _state(p)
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
            after=_state(p),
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
        p = _lock_proposal(session, proposal_id)
        _require(p, (TransferStatus.PROPOSED, TransferStatus.APPROVED), "cancel")
        before = _state(p)
        released: list[StockReservation] = []
        if p.status == TransferStatus.APPROVED.value:
            now = clock.now()
            batches = {
                b.id: b
                for b in lock_batches(
                    session, facility_id=p.donor_facility_id, medicine_id=p.medicine_id
                )
            }
            for r in _active_reservations(session, p.id):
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
            after=_state(p),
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


def dispatch_transfer(
    session: Session,
    clock: Clock,
    policy: Policy,
    proposal_id: uuid.UUID,
    actor: ActorContext,
) -> None:
    as_of = clock.today()
    with write_transaction(session, policy):
        p = _lock_proposal(session, proposal_id)
        _require(p, (TransferStatus.APPROVED,), "dispatch")
        batches = {
            b.id: b
            for b in lock_batches(
                session, facility_id=p.donor_facility_id, medicine_id=p.medicine_id
            )
        }
        reservations = {r.inventory_batch_id: r for r in _active_reservations(session, p.id)}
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
        before = _state(p)
        now = clock.now()
        for item in p.items:
            batch = batches[item.inventory_batch_id]
            batch.on_hand_quantity -= item.quantity
            batch.reserved_quantity -= item.quantity
            _movement(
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
            after={**_state(p), "expected_arrival_date": p.expected_arrival_date.isoformat()},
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
        p = _lock_proposal(session, proposal_id)
        _require(p, (TransferStatus.DISPATCHED_SIMULATED,), "receive")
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
        before = _state(p)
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
            _movement(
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
            after={**_state(p), "received": received},
            actor=actor,
            scope_facility_ids={p.donor_facility_id, p.recipient_facility_id},
        )
