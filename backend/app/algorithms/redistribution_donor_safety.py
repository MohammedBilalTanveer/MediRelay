"""Donor post-transfer protection and rescue calculations."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from app.algorithms.inventory import classify_inbound, inbound_arrivals, usable_lots
from app.algorithms.projection import project_inventory
from app.algorithms.redistribution_allocation import Allocation, truncate
from app.algorithms.redistribution_recipient import RecipientContext
from app.algorithms.redistribution_types import PairData
from app.algorithms.redistribution_units import floor_units
from app.algorithms.types import Arrival, Lot, ProjectionResult

_TOLERANCE = Decimal("1E-9")
_ZERO = Decimal(0)


def donor_projection(
    as_of: date,
    lots: Sequence[Lot],
    arrivals: Sequence[Arrival],
    adc: Decimal,
    horizon: int,
    removed: dict[str, int],
) -> ProjectionResult:
    reduced = tuple(
        Lot(lot.lot_key, lot.units - removed.get(lot.lot_key, 0), lot.expires_on) for lot in lots
    )
    return project_inventory(
        as_of=as_of,
        horizon_days=horizon,
        lots=reduced,
        arrivals=arrivals,
        daily_demand=adc,
    )


def donor_safety(
    recipient: RecipientContext,
    data: PairData,
    adc: Decimal,
    window: int,
    allocations: Sequence[Allocation],
    q0: int,
) -> tuple[int, int]:
    as_of = recipient.as_of
    lots = usable_lots(data.batches, as_of)
    arrivals = inbound_arrivals(classify_inbound(data.inbound, as_of))
    horizon = max(recipient.horizon, window)
    base = donor_projection(as_of, lots, arrivals, adc, horizon, {})
    base_unmet = sum((day.unmet for day in base.days[:window]), _ZERO)
    projection_cache: dict[int, ProjectionResult] = {}

    def run(quantity: int) -> ProjectionResult:
        cached = projection_cache.get(quantity)
        if cached is not None:
            return cached
        projected = donor_projection(
            as_of,
            lots,
            arrivals,
            adc,
            horizon,
            truncate(allocations, quantity),
        )
        projection_cache[quantity] = projected
        return projected

    def passes(quantity: int) -> bool:
        after = run(quantity)
        return sum((day.unmet for day in after.days[:window]), _ZERO) <= base_unmet + _TOLERANCE

    if passes(q0):
        quantity = q0
    else:
        low, high = 0, q0
        while high - low > 1:
            mid = (low + high) // 2
            if passes(mid):
                low = mid
            else:
                high = mid
        quantity = low
    rescued = 0
    if quantity > 0:
        residual_after = run(quantity).total_expired_residual
        rescued = max(
            0,
            floor_units(base.total_expired_residual - residual_after),
        )
    return quantity, rescued
