"""Row locking, the T1 status guard and ledger helpers shared by transfer transitions.

Locking order everywhere: proposal row first, then the donor's batch rows ordered by id.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import (
    MovementType,
    ReservationStatus,
    TransferStatus,
)
from app.core.actors import ActorContext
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
)
from app.services.transfers.constants import TRANSFER_ENTITY_TYPE


def lock_proposal(session: Session, proposal_id: uuid.UUID) -> TransferProposal:
    row = session.scalars(
        select(TransferProposal)
        .where(TransferProposal.id == proposal_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if row is None:
        raise NotFoundError("Transfer proposal not found.")
    return row


def require_status(p: TransferProposal, allowed: tuple[TransferStatus, ...], action: str) -> None:
    if p.status not in {s.value for s in allowed}:
        raise ConflictError(
            f"Cannot {action} a transfer in status '{p.status}' (T1).",
            details={
                "current_status": p.status,
                "allowed_from": [s.value for s in allowed],
                "action": action,
            },
        )


def active_reservations(session: Session, proposal_id: uuid.UUID) -> list[StockReservation]:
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


def audit_state(p: TransferProposal) -> dict[str, Any]:
    return {"status": p.status, "proposal_code": p.proposal_code}


def record_movement(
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
