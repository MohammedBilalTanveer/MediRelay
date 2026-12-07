"""DOMAIN_RULES §20 (A1-A5), §21 (BT1-BT4), §22 (EQ1-EQ3) — pure algorithm tests."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.algorithms.anomaly import detect_anomalies, median, without_anomalies
from app.algorithms.backtest import (
    MIN_EVALUATED_POINTS,
    MethodScore,
    backtest_origins,
    backtest_pair,
)
from app.algorithms.enums import ConsumptionDataStatus, ReasonCode
from app.algorithms.equity import FacilityEquityInput, assess_equity
from app.algorithms.types import ConsumptionRecord, Policy

D = date(2026, 12, 7)
OBS = ConsumptionDataStatus.OBSERVED


def series(
    values: dict[int, int | None], status: ConsumptionDataStatus = OBS
) -> list[ConsumptionRecord]:
    """`values` maps days-ago -> quantity (None = missing record)."""
    out = []
    for ago, qty in values.items():
        day = D - timedelta(days=ago)
        if qty is None:
            out.append(ConsumptionRecord(day, None, ConsumptionDataStatus.MISSING))
        else:
            out.append(ConsumptionRecord(day, qty, status))
    return out


def flat(days: int, qty: int) -> dict[int, int | None]:
    return {ago: qty for ago in range(days, 0, -1)}


# ---------------------------------------------------------------- anomaly


def test_median_even_and_odd() -> None:
    assert median([Decimal(1), Decimal(3), Decimal(2)]) == 2
    assert median([Decimal(1), Decimal(2), Decimal(3), Decimal(4)]) == Decimal("2.5")
    with pytest.raises(ValueError):
        median([])


def test_flat_series_has_no_anomalies() -> None:
    result = detect_anomalies(series(flat(90, 10)), D)
    assert result.points == ()
    assert result.evaluated_days == 30
    assert not result.baseline_insufficient


def test_spike_and_drop_are_flagged_with_mad_floor() -> None:
    values = flat(90, 10)
    values[5] = 40  # spike
    values[3] = 0  # drop
    result = detect_anomalies(series(values), D)
    by_day = {p.day: p for p in result.points}
    spike = by_day[D - timedelta(days=5)]
    assert spike.reason_code is ReasonCode.DEMAND_SPIKE
    assert spike.baseline_median == 10
    assert spike.mad == 0  # flat baseline: MAD floored to 1 in the z computation (A2)
    assert spike.robust_z == Decimal("0.6745") * 30
    assert spike.deviation_abs == 30
    assert spike.deviation_pct == 300
    drop = by_day[D - timedelta(days=3)]
    assert drop.reason_code is ReasonCode.DEMAND_DROP
    assert drop.robust_z < 0
    assert len(result.points) == 2


def test_threshold_boundary_is_inclusive() -> None:
    # z = 0.6745 * dev / 1 ; dev = 6 -> 4.047 (flag), dev = 5 -> 3.3725 (no flag)
    values = flat(90, 10)
    values[10] = 16
    values[8] = 15
    flagged = {p.day for p in detect_anomalies(series(values), D).points}
    assert D - timedelta(days=10) in flagged
    assert D - timedelta(days=8) not in flagged


def test_missing_and_imputed_days_are_never_flagged() -> None:
    values = flat(90, 10)
    values[4] = None
    records = [*series(values), ConsumptionRecord(D - timedelta(days=95), 5, OBS)]
    records = [r for r in records if r.day != D - timedelta(days=2)]
    records.append(ConsumptionRecord(D - timedelta(days=2), 500, ConsumptionDataStatus.IMPUTED))
    assert detect_anomalies(records, D).points == ()


def test_duplicate_day_is_treated_as_missing() -> None:
    records = series(flat(90, 10))
    records.append(ConsumptionRecord(D - timedelta(days=6), 999, OBS))
    assert detect_anomalies(records, D).points == ()


def test_insufficient_baseline() -> None:
    result = detect_anomalies(series(flat(20, 10)), D)
    # days 20..1: day k has 20-k prior observed days; need >= 14 -> only days 6..1 evaluable
    assert result.evaluated_days == 6
    assert detect_anomalies(series(flat(10, 10)), D).baseline_insufficient


def test_zero_median_gives_null_pct() -> None:
    values = flat(90, 0)
    values[2] = 9
    (point,) = detect_anomalies(series(values), D).points
    assert point.deviation_pct is None
    assert point.reason_code is ReasonCode.DEMAND_SPIKE


def test_without_anomalies_marks_days_missing_without_mutation() -> None:
    records = series(flat(5, 10))
    flagged = {D - timedelta(days=2)}
    cleaned = without_anomalies(records, flagged)
    assert [r.data_status for r in cleaned].count(ConsumptionDataStatus.MISSING) == 1
    assert all(r.data_status is OBS for r in records)


# ---------------------------------------------------------------- backtest


def test_origins_are_weekly_and_before_as_of() -> None:
    origins = backtest_origins(D)
    assert origins[0] == D - timedelta(days=56)
    assert origins[-1] == D - timedelta(days=7)
    assert len(origins) == 8


def test_constant_demand_has_zero_error() -> None:
    result = backtest_pair(series(flat(90, 10)), D, Policy())
    for score in result.scores.values():
        assert score.points == 56
        assert score.mae == 0
        assert score.wape == 0
    assert result.sufficient


def test_step_change_is_scored_against_future_only() -> None:
    # demand 10/day until D-14, then 20/day: origin D-7 forecasts from the past (no look-ahead)
    values = {ago: (10 if ago > 14 else 20) for ago in range(90, 0, -1)}
    result = backtest_pair(series(values), D, Policy())
    weighted = result.scores["weighted_30_7"]
    adc7 = result.scores["adc_7_only"]
    assert weighted.mae is not None and adc7.mae is not None
    assert adc7.mae < weighted.mae  # the 7-day window adapts faster to the step
    assert weighted.wape is not None and weighted.wape > 0


def test_insufficient_history_is_flagged() -> None:
    result = backtest_pair(series(flat(10, 10)), D, Policy())
    assert result.scores["weighted_30_7"].points < MIN_EVALUATED_POINTS
    assert not result.sufficient


def test_method_score_pooling_and_null_wape() -> None:
    pooled = MethodScore(Decimal(10), 0, 5) + MethodScore(Decimal(0), 0, 5)
    assert pooled.mae == 1
    assert pooled.wape is None
    assert MethodScore().mae is None


# ---------------------------------------------------------------- equity


def test_equity_shares_and_underserved_flag() -> None:
    rows = [
        FacilityEquityInput(
            "A",
            critical_pairs=3,
            high_pairs=1,
            transfers_received=0,
            transfers_sent=0,
            inbound_pending=0,
        ),
        FacilityEquityInput(
            "B",
            critical_pairs=1,
            high_pairs=1,
            transfers_received=2,
            transfers_sent=0,
            inbound_pending=0,
        ),
        FacilityEquityInput(
            "C",
            critical_pairs=0,
            high_pairs=2,
            transfers_received=0,
            transfers_sent=2,
            inbound_pending=1,
        ),
    ]
    a, b, c = assess_equity(rows)
    assert a.underserved and a.reason_codes == (ReasonCode.UNDERSERVED_FACILITY,)
    assert not b.underserved  # received transfers
    assert not c.underserved  # no critical pairs
    assert a.share_of_network_critical_high_pct == Decimal("50.0")
    assert b.share_of_network_critical_high_pct == Decimal("25.0")


def test_equity_no_risk_network() -> None:
    (row,) = assess_equity([FacilityEquityInput("A", 0, 0, 0, 0, 0)])
    assert row.share_of_network_critical_high_pct == 0
    assert not row.underserved
