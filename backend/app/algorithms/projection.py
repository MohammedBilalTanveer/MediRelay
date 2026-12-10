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


# The day loop applies arrivals, expiry and FEFO consumption in the order DOMAIN_RULES section 6
# defines; splitting it would spread one audited sequence across helpers (D-079 exception).
def project_inventory(  # noqa: C901
    *,
    as_of: date,
    horizon_days: int,
    lots: Sequence[Lot],
    arrivals: Sequence[Arrival],
    daily_demand: Decimal,
) -> ProjectionResult:
    """Run the section 6 engine: arrivals (C6), then expiry (B1/P2), then FEFO consumption (P4)."""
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

    end = as_of + timedelta(days=horizon_days)
    pending: dict[date, list[_State]] = {}
    states: list[_State] = [_State(lot, None) for lot in lots]
    active: list[_State] = list(states)
    for arrival in arrivals:
        if arrival.arrival_date >= end:
            continue
        state = _State(arrival.lot, arrival.arrival_date)
        states.append(state)
        pending.setdefault(arrival.arrival_date, []).append(state)

    days: list[ProjectionDay] = []
    opening = sum((s.remaining for s in active), _ZERO)
    stockout: date | None = None
    for offset in range(horizon_days):
        day = as_of + timedelta(days=offset)
        arrived = _ZERO
        for state in pending.get(day, []):
            active.append(state)
            arrived += state.remaining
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
        active = survivors
        need = daily_demand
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
        if need > 0 and stockout is None:
            stockout = day
        closing = opening + arrived - expired - consumed
        days.append(ProjectionDay(day, opening, arrived, expired, consumed, need, closing))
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
