"""Write-transaction helper: lock_timeout, commit/rollback and conflict translation (T3)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.algorithms.types import Policy
from app.core.errors import ConflictError
from app.models import InventoryBatch

_LOCK_STATES = {"55P03", "40P01"}  # lock_not_available, deadlock_detected


@contextmanager
def write_transaction(session: Session, policy: Policy) -> Iterator[None]:
    """Run a state change in one transaction; commit on success, roll back on any error."""
    try:
        session.execute(
            select(func.set_config("lock_timeout", f"{policy.lock_timeout_ms}ms", True))
        )
        yield
        session.commit()
    except OperationalError as exc:
        session.rollback()
        if getattr(exc.orig, "sqlstate", None) in _LOCK_STATES:
            raise ConflictError(
                "Inventory changed while processing; refresh and review again.",
                code="CONCURRENT_MODIFICATION",
            ) from exc
        raise
    except BaseException:
        session.rollback()
        raise


def lock_batches(
    session: Session, *, facility_id: uuid.UUID, medicine_id: uuid.UUID
) -> list[InventoryBatch]:
    """Lock every batch of one (facility, medicine) pair ordered by id; fresh values."""
    return list(
        session.scalars(
            select(InventoryBatch)
            .where(
                InventoryBatch.facility_id == facility_id,
                InventoryBatch.medicine_id == medicine_id,
            )
            .order_by(InventoryBatch.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )


def lock_batches_by_id(session: Session, ids: Sequence[uuid.UUID]) -> list[InventoryBatch]:
    return list(
        session.scalars(
            select(InventoryBatch)
            .where(InventoryBatch.id.in_(ids))
            .order_by(InventoryBatch.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )
