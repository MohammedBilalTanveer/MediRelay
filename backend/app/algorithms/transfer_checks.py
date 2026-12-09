"""Pure transfer item checks shared by proposal validation (T2/T3) and dispatch (T6).

No DB, IO or clock. Each check returns a `FailedCheck` with a stable `check` name, an existing
reason code and a human-readable detail. The workflow services decide what a failure means
(422 on create, 409 on approve/dispatch); this module only decides *whether* a rule fails.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from app.algorithms.enums import BatchStatus, CandidateStatus, ReasonCode
from app.algorithms.redistribution_types import BatchAllocation, DonorCandidate
from app.algorithms.types import BatchState


@dataclass(frozen=True, slots=True)
class FailedCheck:
    check: str
    reason_code: ReasonCode
    detail: str

    def as_dict(self) -> dict[str, str]:
        return {"check": self.check, "reason_code": self.reason_code.value, "detail": self.detail}


def batch_status_reason(status: BatchStatus) -> ReasonCode:
    """B5 reason code for a non-available batch, e.g. `recalled` -> `BATCH_RECALLED`."""
    return ReasonCode(f"BATCH_{status.value.upper()}")


def unusable_batch_check(
    *, batch_number: str, status: BatchStatus, expires_on: date | None, as_of: date
) -> FailedCheck | None:
    """B5 (status must be `available`) then B1 (expiry must be after the business date)."""
    if status is not BatchStatus.AVAILABLE:
        return FailedCheck(
            "batch_status",
            batch_status_reason(status),
            f"Batch {batch_number} is {status.value} (B5).",
        )
    if expires_on is None or expires_on <= as_of:
        return FailedCheck(
            "batch_expiry", ReasonCode.BATCH_EXPIRED, f"Batch {batch_number} is expired (B1)."
        )
    return None


def _item_checks(
    quantity: int,
    state: BatchState,
    allocation: BatchAllocation | None,
    *,
    engine_feasible: bool,
    arrival: date | None,
    as_of: date,
    receiving_buffer_days: int,
) -> list[FailedCheck]:
    """Checks for one requested item whose batch is held by the donor."""
    label = state.batch_number
    unusable = unusable_batch_check(
        batch_number=label, status=state.status, expires_on=state.expires_on, as_of=as_of
    )
    if unusable is not None:
        return [unusable]
    if state.available == 0:
        return [
            FailedCheck(
                "batch_available",
                ReasonCode.STOCK_ALREADY_RESERVED,
                f"Batch {label} is fully reserved.",
            )
        ]
    expires_on = state.expires_on
    if (
        arrival is not None
        and expires_on is not None
        and expires_on <= arrival + timedelta(days=receiving_buffer_days)
    ):
        return [
            FailedCheck(
                "batch_shelf_life",
                ReasonCode.BATCH_EXPIRES_BEFORE_ARRIVAL,
                f"Batch {label} expires before arrival plus the receiving buffer (B4).",
            )
        ]
    failed: list[FailedCheck] = []
    if quantity > state.available:
        failed.append(
            FailedCheck(
                "item_quantity",
                ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY,
                f"Batch {label}: {quantity} requested, {state.available} available.",
            )
        )
    if engine_feasible and allocation is None:
        failed.append(
            FailedCheck(
                "batch_allocation",
                ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY,
                f"Batch {label} is not part of the engine allocation for this donor.",
            )
        )
    elif allocation is not None and quantity > allocation.absorbable_units:
        failed.append(
            FailedCheck(
                "item_absorbable",
                ReasonCode.RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY,
                f"Batch {label}: recipient can absorb {allocation.absorbable_units} units "
                "before expiry.",
            )
        )
    return failed


def check_transfer_items(
    items: Sequence[tuple[uuid.UUID, int]],
    *,
    donor_batches: Mapping[str, BatchState],
    candidate: DonorCandidate | None,
    as_of: date,
    receiving_buffer_days: int,
    unknown_batch: Callable[[uuid.UUID], FailedCheck],
) -> tuple[list[FailedCheck], int]:
    """T2 per-item checks in request order; returns the failures and the requested total.

    `unknown_batch` explains a batch the donor does not hold (not found, other medicine or other
    facility); the caller supplies it because answering needs a database lookup.
    """
    engine_feasible = candidate is not None and candidate.status is CandidateStatus.FEASIBLE
    allocations = {b.batch_id: b for b in candidate.batches} if candidate is not None else {}
    arrival = candidate.estimated_arrival_date if candidate is not None else None
    failed: list[FailedCheck] = []
    seen: set[uuid.UUID] = set()
    total = 0
    for batch_id, quantity in items:
        total += quantity
        if batch_id in seen:
            failed.append(
                FailedCheck(
                    "duplicate_item",
                    ReasonCode.NO_ELIGIBLE_BATCH,
                    f"Batch {batch_id} listed twice.",
                )
            )
            continue
        seen.add(batch_id)
        state = donor_batches.get(str(batch_id))
        if state is None:
            failed.append(unknown_batch(batch_id))
            continue
        failed.extend(
            _item_checks(
                quantity,
                state,
                allocations.get(str(batch_id)),
                engine_feasible=engine_feasible,
                arrival=arrival,
                as_of=as_of,
                receiving_buffer_days=receiving_buffer_days,
            )
        )
    return failed, total


def check_transfer_total(total: int, candidate: DonorCandidate) -> FailedCheck | None:
    """Q7/R4.10 donor surplus, then the engine's maximum transferable quantity (feasible only)."""
    if total > candidate.donor_surplus:
        return FailedCheck(
            "donor_surplus",
            ReasonCode.DONOR_PROTECTED_STOCK_BREACH,
            f"{total} units exceed the donor surplus of {candidate.donor_surplus} (Q7).",
        )
    if total > candidate.transfer_quantity:
        return FailedCheck(
            "transfer_quantity",
            ReasonCode.INSUFFICIENT_TRANSFERABLE_QUANTITY,
            f"{total} units exceed the maximum transferable quantity "
            f"{candidate.transfer_quantity} (recipient gap, absorbable units, donor safety).",
        )
    return None


def dispatch_item_check(
    *,
    batch_number: str,
    status: BatchStatus,
    expires_on: date,
    on_hand: int,
    reserved: int,
    item_quantity: int,
    reservation_quantity: int | None,
    as_of: date,
) -> FailedCheck | None:
    """T6/T8 dispatch guard for one approved item.

    The batch must still be usable, the proposal's active reservation must exist and equal the
    item quantity, and the batch must still hold those units on hand and reserved.
    """
    unusable = unusable_batch_check(
        batch_number=batch_number, status=status, expires_on=expires_on, as_of=as_of
    )
    if unusable is not None:
        return unusable
    if reservation_quantity is None or on_hand < item_quantity:
        return FailedCheck(
            "reservation",
            ReasonCode.STOCK_ALREADY_RESERVED,
            f"Batch {batch_number} no longer holds the reserved units.",
        )
    if reservation_quantity != item_quantity or reserved < item_quantity:
        return FailedCheck(
            "reservation_quantity",
            ReasonCode.STOCK_ALREADY_RESERVED,
            f"Batch {batch_number}: active reservation of {reservation_quantity} and batch "
            f"reserved quantity of {reserved} do not cover the {item_quantity} approved "
            "units (T8).",
        )
    return None
