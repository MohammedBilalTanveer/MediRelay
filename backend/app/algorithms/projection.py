"""FEFO inventory projection engine (projection-1.0.0, DOMAIN_RULES section 6, P1-P4).

Everything stays unrounded `Decimal`; callers round per P1 / C3.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from app.algorithms.types import (
    Arrival,
    Lot,
    LotOutcome,
    ProjectionDay,
    ProjectionResult,
)

_ZERO = Decimal(0)
# Decimal division (e.g. adc = 2/3) is rounded at 28 digits, so exact-boundary arithmetic can leave
# dust of ~1e-27 units. Anything at or below this tolerance is treated as exactly zero so a lot
# that is mathematically consumed to the last unit is not reported as short by one day.
_EPS = Decimal("1E-12")


class _State:
    """Mutable per-lot bookkeeping, internal to one projection run."""

    __slots__ = ("arrival_date", "consumed", "expired_on", "lot", "remaining", "residual")

    def __init__(self, lot: Lot, arrival_date: date | None) -> None:
        self.lot = lot
        self.arrival_date = arrival_date
        self.remaining = Decimal(lot.units)
        self.consumed = _ZERO
        self.residual = _ZERO
        self.expired_on: date | None = None


def _fefo_key(state: _State) -> tuple[bool, date, str]:
    expires = state.lot.expires_on
    return (expires is None, expires or date.min, state.lot.lot_key)  # unknown expiry LAST


def _validate(
    *,
    as_of: date,
    horizon_days: int,
    lots: Sequence[Lot],
    arrivals: Sequence[Arrival],
    daily_demand: Decimal,
) -> None:
    if horizon_days < 1:
        raise ValueError("horizon_days must be >= 1")
    if daily_demand < 0:
        raise ValueError("daily_demand must be >= 0")
    keys: set[str] = set()
    for lot in lots:
        if lot.lot_key in keys:
            raise ValueError(f"duplicate lot_key: {lot.lot_key}")
        keys.add(lot.lot_key)
    for arrival in arrivals:
        if arrival.arrival_date < as_of:
            raise ValueError("arrival before as_of")
        if arrival.lot.lot_key in keys:
            raise ValueError(f"duplicate lot_key: {arrival.lot.lot_key}")
        keys.add(arrival.lot.lot_key)


def _schedule_arrivals(
    arrivals: Sequence[Arrival], end: date
) -> tuple[list[_State], dict[date, list[_State]]]:
    """Arrivals inside the horizon, in input order and grouped by arrival date."""
    scheduled: list[_State] = []
    pending: dict[date, list[_State]] = {}
    for arrival in arrivals:
        if arrival.arrival_date < end:
            state = _State(arrival.lot, arrival.arrival_date)
            scheduled.append(state)
            pending.setdefault(arrival.arrival_date, []).append(state)
    return scheduled, pending


def _expire(active: list[_State], day: date) -> tuple[list[_State], Decimal]:
    """B1/P2 - lots expiring on or before `day` leave with their residual; returns survivors."""
    expired = _ZERO
    survivors: list[_State] = []
    for state in active:
        expires = state.lot.expires_on
        if expires is not None and expires <= day:
            if state.remaining > 0:
                state.residual = state.remaining
                state.expired_on = day
                expired += state.remaining
            state.remaining = _ZERO
        else:
            survivors.append(state)
    return survivors, expired


def _consume_fefo(active: Sequence[_State], demand: Decimal) -> tuple[Decimal, Decimal]:
    """P4 - draw `demand` from lots in FEFO order; returns (consumed, unmet)."""
    need = demand
    consumed = _ZERO
    for state in sorted(active, key=_fefo_key):
        if need <= 0:
            break
        take = min(state.remaining, need)
        if abs(state.remaining - need) <= _EPS:
            take = state.remaining  # absorb rounding dust at an exact boundary
        state.remaining -= take
        state.consumed += take
        consumed += take
        need -= take
    if need <= _EPS:
        need = _ZERO
    return consumed, need


def project_inventory(
    *,
    as_of: date,
    horizon_days: int,
    lots: Sequence[Lot],
    arrivals: Sequence[Arrival],
    daily_demand: Decimal,
) -> ProjectionResult:
    """Run the section 6 engine: arrivals (C6), then expiry (B1/P2), then FEFO consumption (P4).

    Each day applies those three steps in that order; the helpers above hold one step each.
    """
    _validate(
        as_of=as_of,
        horizon_days=horizon_days,
        lots=lots,
        arrivals=arrivals,
        daily_demand=daily_demand,
    )
    scheduled, pending = _schedule_arrivals(arrivals, as_of + timedelta(days=horizon_days))
    active: list[_State] = [_State(lot, None) for lot in lots]
    states: list[_State] = [*active, *scheduled]

    days: list[ProjectionDay] = []
    opening = sum((s.remaining for s in active), _ZERO)
    stockout: date | None = None
    for offset in range(horizon_days):
        day = as_of + timedelta(days=offset)
        arriving = pending.get(day, [])
        active.extend(arriving)
        arrived = sum((s.remaining for s in arriving), _ZERO)
        active, expired = _expire(active, day)
        consumed, unmet = _consume_fefo(active, daily_demand)
        if unmet > 0 and stockout is None:
            stockout = day
        closing = opening + arrived - expired - consumed
        days.append(ProjectionDay(day, opening, arrived, expired, consumed, unmet, closing))
        opening = closing

    outcomes = [
        LotOutcome(
            lot_key=s.lot.lot_key,
            expires_on=s.lot.expires_on,
            arrival_date=s.arrival_date,
            initial_units=s.lot.units,
            consumed=s.consumed,
            expired_residual=s.residual,
            expired_on=s.expired_on,
            remaining_at_horizon_end=s.remaining,
        )
        for s in sorted(states, key=lambda s: (s.arrival_date or as_of, s.lot.lot_key))
    ]
    return ProjectionResult(
        as_of=as_of,
        horizon_days=horizon_days,
        daily_demand=daily_demand,
        days=tuple(days),
        lots=tuple(outcomes),
        stockout_date=stockout,
        total_unmet=sum((d.unmet for d in days), _ZERO),
        total_expired_residual=sum((s.residual for s in states), _ZERO),
    )
