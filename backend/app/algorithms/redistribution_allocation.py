"""FEFO batch allocation and transfer truncation for redistribution."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.algorithms.projection import project_inventory
from app.algorithms.redistribution_recipient import RecipientContext
from app.algorithms.redistribution_units import floor_units
from app.algorithms.types import Arrival, BatchState, Lot


@dataclass(frozen=True, slots=True)
class EligibleBatch:
    batch: BatchState
    expires_on: date


@dataclass(frozen=True, slots=True)
class Allocation:
    batch: BatchState
    expires_on: date
    absorbable: int
    take: int


def allocate(
    recipient: RecipientContext,
    adc: Decimal,
    eligible: Sequence[EligibleBatch],
    arrival: date,
    need: int,
    surplus: int,
) -> list[Allocation]:
    buffer_days = timedelta(days=recipient.policy.receiving_buffer_days)
    placed: list[Arrival] = []
    remaining_need = need
    remaining_surplus = surplus
    result: list[Allocation] = []
    for candidate in sorted(
        eligible,
        key=lambda item: (item.expires_on, item.batch.batch_id),
    ):
        batch = candidate.batch
        expires_on = candidate.expires_on
        cutoff = expires_on - buffer_days
        key = f"candidate:{batch.batch_id}"
        probe = Arrival(arrival, Lot(key, batch.available, expires_on))
        projection = project_inventory(
            as_of=recipient.as_of,
            horizon_days=(cutoff - recipient.as_of).days,
            lots=recipient.lots,
            arrivals=(*recipient.arrivals, *placed, probe),
            daily_demand=adc,
        )
        outcome = next(row for row in projection.lots if row.lot_key == key)
        absorbable = floor_units(outcome.consumed)
        take = max(
            0,
            min(remaining_need, batch.available, absorbable, remaining_surplus),
        )
        result.append(Allocation(batch, expires_on, absorbable, take))
        if take > 0:
            placed.append(Arrival(arrival, Lot(key, take, expires_on)))
            remaining_need -= take
            remaining_surplus -= take
    return result


def truncate(
    allocations: Sequence[Allocation],
    quantity: int,
) -> dict[str, int]:
    left = quantity
    taken: dict[str, int] = {}
    for allocation in allocations:
        selected = min(allocation.take, left)
        if selected > 0:
            taken[allocation.batch.batch_id] = selected
            left -= selected
    return taken
