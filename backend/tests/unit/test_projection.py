"""Section 6 projection engine: FEFO, expiry-before-consumption, arrivals (hand-calculated)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.algorithms.projection import project_inventory
from app.algorithms.types import Arrival, Lot, LotOutcome

D = date(2026, 12, 7)


def day(n: int) -> date:
    return D + timedelta(days=n)


def outcome(result_lots: tuple[LotOutcome, ...], key: str) -> LotOutcome:
    return next(o for o in result_lots if o.lot_key == key)


def test_fefo_across_two_lots_exact_per_lot_consumption() -> None:
    # A: 10 units expiring D+10, B: 10 units expiring D+20; 4/day.
    # d0 A4, d1 A4, d2 A2+B2, d3 B4, d4 B4 (B empty), d5+ unmet.
    r = project_inventory(
        as_of=D,
        horizon_days=10,
        lots=[Lot("B", 10, day(20)), Lot("A", 10, day(10))],
        arrivals=[],
        daily_demand=Decimal(4),
    )
    assert outcome(r.lots, "A").consumed == Decimal(10)
    assert outcome(r.lots, "B").consumed == Decimal(10)
    assert r.stockout_date == day(5)
    assert r.total_unmet == Decimal(20)
    assert r.total_expired_residual == Decimal(0)
    assert r.days[0].opening_available == Decimal(20)
    assert r.days[0].closing_available == Decimal(16)
    assert r.days[2].consumed == Decimal(4)
    assert r.days[4].closing_available == Decimal(0)
    assert r.days[4].unmet == Decimal(0)
    assert r.days[5].unmet == Decimal(4)
    assert r.days[5].opening_available == Decimal(0)


def test_expiry_applied_before_consumption_with_residual() -> None:
    # A: 100 units expiring D+2, B: 4 units far; 4/day. d2: A expires (96 left) BEFORE consuming.
    r = project_inventory(
        as_of=D,
        horizon_days=5,
        lots=[Lot("A", 100, day(2)), Lot("B", 4, day(30))],
        arrivals=[],
        daily_demand=Decimal(4),
    )
    a = outcome(r.lots, "A")
    assert a.consumed == Decimal(8)
    assert a.expired_residual == Decimal(92)
    assert a.expired_on == day(2)
    assert a.remaining_at_horizon_end == Decimal(0)
    assert outcome(r.lots, "B").consumed == Decimal(4)
    d2 = r.days[2]
    assert (d2.opening_available, d2.expired, d2.consumed, d2.closing_available) == (
        Decimal(96),
        Decimal(92),
        Decimal(4),
        Decimal(0),
    )
    assert r.stockout_date == day(3)
    assert r.total_unmet == Decimal(8)
    assert r.total_expired_residual == Decimal(92)


def test_lot_expiring_on_day_d_contributes_nothing_on_d() -> None:
    r = project_inventory(
        as_of=D,
        horizon_days=3,
        lots=[Lot("A", 10, day(1))],
        arrivals=[],
        daily_demand=Decimal(3),
    )
    assert r.days[0].consumed == Decimal(3)
    assert r.days[1].expired == Decimal(7)
    assert r.days[1].consumed == Decimal(0)
    assert r.days[1].unmet == Decimal(3)
    assert r.stockout_date == day(1)


def test_lot_already_expired_at_as_of_is_removed_on_first_day() -> None:
    r = project_inventory(
        as_of=D,
        horizon_days=2,
        lots=[Lot("A", 10, D)],
        arrivals=[],
        daily_demand=Decimal(1),
    )
    assert r.days[0].expired == Decimal(10)
    assert r.stockout_date == D


def test_inbound_before_stockout_shifts_stockout() -> None:
    base = {"as_of": D, "horizon_days": 10, "daily_demand": Decimal(5)}
    lots = [Lot("A", 10, day(100))]
    none = project_inventory(lots=lots, arrivals=[], **base)  # type: ignore[arg-type]
    assert none.stockout_date == day(2)
    early = project_inventory(
        lots=lots,
        arrivals=[Arrival(day(1), Lot("in", 10, None))],
        **base,  # type: ignore[arg-type]
    )
    assert early.stockout_date == day(4)
    assert early.days[1].arrivals == Decimal(10)
    # arrival exactly on the would-be stockout day is available from the start of that day (C6)
    same_day = project_inventory(
        lots=lots,
        arrivals=[Arrival(day(2), Lot("in", 10, None))],
        **base,  # type: ignore[arg-type]
    )
    assert same_day.stockout_date == day(4)


def test_inbound_after_stockout_does_not_prevent_it() -> None:
    r = project_inventory(
        as_of=D,
        horizon_days=10,
        lots=[Lot("A", 10, day(100))],
        arrivals=[Arrival(day(3), Lot("in", 10, None))],
        daily_demand=Decimal(5),
    )
    assert r.stockout_date == day(2)
    assert r.days[2].unmet == Decimal(5)
    assert r.days[3].consumed == Decimal(5)


def test_unknown_expiry_consumed_last_and_never_expires() -> None:
    r = project_inventory(
        as_of=D,
        horizon_days=2,
        lots=[Lot("K", 10, None), Lot("X", 10, day(100))],
        arrivals=[],
        daily_demand=Decimal(6),
    )
    assert outcome(r.lots, "X").consumed == Decimal(10)
    assert outcome(r.lots, "K").consumed == Decimal(2)
    assert outcome(r.lots, "K").remaining_at_horizon_end == Decimal(8)

    long = project_inventory(
        as_of=D,
        horizon_days=180,
        lots=[Lot("K", 10, None)],
        arrivals=[],
        daily_demand=Decimal(0),
    )
    k = outcome(long.lots, "K")
    assert (k.expired_residual, k.expired_on, k.remaining_at_horizon_end) == (
        Decimal(0),
        None,
        Decimal(10),
    )


def test_fefo_tie_broken_by_lot_key() -> None:
    r = project_inventory(
        as_of=D,
        horizon_days=1,
        lots=[Lot("b", 5, day(10)), Lot("a", 5, day(10))],
        arrivals=[],
        daily_demand=Decimal(3),
    )
    assert outcome(r.lots, "a").consumed == Decimal(3)
    assert outcome(r.lots, "b").consumed == Decimal(0)


def test_zero_demand_no_consumption_no_stockout() -> None:
    r = project_inventory(
        as_of=D,
        horizon_days=7,
        lots=[Lot("A", 10, day(3))],
        arrivals=[],
        daily_demand=Decimal(0),
    )
    assert all(d.consumed == 0 and d.unmet == 0 for d in r.days)
    assert r.stockout_date is None
    assert r.total_unmet == Decimal(0)
    assert outcome(r.lots, "A").expired_residual == Decimal(10)
    assert outcome(r.lots, "A").expired_on == day(3)


def test_fractional_demand_stays_exact() -> None:
    r = project_inventory(
        as_of=D,
        horizon_days=5,
        lots=[Lot("A", 10, day(100))],
        arrivals=[],
        daily_demand=Decimal("2.5"),
    )
    assert r.days[1].closing_available == Decimal("5.0")
    assert r.days[3].closing_available == Decimal(0)
    assert r.stockout_date == day(4)
    assert r.total_unmet == Decimal("2.5")
    assert outcome(r.lots, "A").consumed == Decimal(10)


def test_arrivals_beyond_horizon_ignored_and_outcomes_ordered() -> None:
    r = project_inventory(
        as_of=D,
        horizon_days=7,
        lots=[Lot("z", 5, day(100))],
        arrivals=[
            Arrival(day(7), Lot("late", 50, None)),
            Arrival(day(6), Lot("in-b", 50, None)),
            Arrival(day(2), Lot("in-a", 50, None)),
        ],
        daily_demand=Decimal(1),
    )
    assert [o.lot_key for o in r.lots] == ["z", "in-a", "in-b"]
    assert [o.arrival_date for o in r.lots] == [None, day(2), day(6)]
    assert r.days[6].arrivals == Decimal(50)
    assert sum((d.arrivals for d in r.days), Decimal(0)) == Decimal(100)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"horizon_days": 0},
        {"daily_demand": Decimal(-1)},
        {"arrivals": [Arrival(D - timedelta(days=1), Lot("in", 1, None))]},
        {"lots": [Lot("A", 1, None), Lot("A", 2, None)]},
        {"arrivals": [Arrival(day(1), Lot("A", 1, None))]},  # clashes with lot A
        {"arrivals": [Arrival(day(99), Lot("A", 1, None))]},  # clash checked even beyond horizon
    ],
)
def test_invalid_inputs_raise(kwargs: dict[str, object]) -> None:
    params: dict[str, object] = {
        "as_of": D,
        "horizon_days": 7,
        "lots": [Lot("A", 1, None)],
        "arrivals": [],
        "daily_demand": Decimal(1),
    }
    params.update(kwargs)
    with pytest.raises(ValueError):
        project_inventory(**params)  # type: ignore[arg-type]


# --- WA-R1 regression / edge cases --------------------------------------------------------

DUST = Decimal("1E-12")


def test_rounded_adc_exact_boundary_does_not_stock_out_a_day_early() -> None:
    # Regression (WA-R1): 2/3 is rounded up at 28 digits; 3 x adc exceeded 2 units by 1e-28 and
    # the engine reported a stockout on day 2 instead of day 3.
    r = project_inventory(
        as_of=D,
        horizon_days=7,
        lots=[Lot("A", 2, None)],
        arrivals=[],
        daily_demand=Decimal(2) / Decimal(3),
    )
    assert r.stockout_date == day(3)
    assert r.days[2].unmet == Decimal(0)
    assert r.days[2].closing_available < DUST
    assert outcome(r.lots, "A").remaining_at_horizon_end < DUST


def test_rounded_adc_dust_is_not_expiry_residual() -> None:
    r = project_inventory(
        as_of=D,
        horizon_days=5,
        lots=[Lot("A", 10, day(3))],
        arrivals=[],
        daily_demand=Decimal(10) / Decimal(3),
    )
    a = outcome(r.lots, "A")
    assert abs(a.consumed - Decimal(10)) < DUST
    assert a.expired_residual < DUST


def test_conservation_no_double_counting_across_lots() -> None:
    r = project_inventory(
        as_of=D,
        horizon_days=12,
        lots=[Lot("A", 7, day(4)), Lot("B", 9, day(6)), Lot("C", 30, None)],
        arrivals=[Arrival(day(2), Lot("in", 5, day(5)))],
        daily_demand=Decimal(3),
    )
    for lot in r.lots:
        total = lot.consumed + lot.expired_residual + lot.remaining_at_horizon_end
        assert total == lot.initial_units
    assert sum(lot.consumed for lot in r.lots) == sum(d.consumed for d in r.days)
    for d in r.days:
        assert d.consumed + d.unmet == Decimal(3)  # demand is allocated exactly once per day
    assert r.total_expired_residual == sum(lot.expired_residual for lot in r.lots)


def test_demand_allocated_once_not_per_lot() -> None:
    # Two lots, 3/day: total consumption over 4 days is 12, never 3 x number of lots.
    r = project_inventory(
        as_of=D,
        horizon_days=4,
        lots=[Lot("A", 100, day(50)), Lot("B", 100, day(60))],
        arrivals=[],
        daily_demand=Decimal(3),
    )
    assert sum(lot.consumed for lot in r.lots) == Decimal(12)
    assert outcome(r.lots, "B").consumed == Decimal(0)
