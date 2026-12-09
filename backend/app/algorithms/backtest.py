"""Rolling-origin forecast backtest (DOMAIN_RULES §21, backtest-rolling-1.0.0). Pure.

For each weekly origin the demand baseline is recomputed from records strictly before the origin
(no look-ahead) and compared with the observed consumption of the following seven days.
Scores describe the synthetic dataset only.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from app.algorithms.anomaly import observed_by_day
from app.algorithms.demand import compute_demand_baseline
from app.algorithms.types import ConsumptionRecord, DemandBaseline, Policy

ORIGIN_COUNT = 8
ORIGIN_STEP_DAYS = 7
HORIZON_DAYS = 7
MIN_EVALUATED_POINTS = 7
BacktestMethod = Literal["weighted_30_7", "adc_30_only", "adc_7_only"]
METHODS: tuple[BacktestMethod, ...] = ("weighted_30_7", "adc_30_only", "adc_7_only")
PRIMARY_METHOD: BacktestMethod = "weighted_30_7"


@dataclass(frozen=True, slots=True)
class MethodScore:
    """Additive error accumulator; MAE/WAPE are derived so pools can be merged exactly."""

    abs_error_sum: Decimal = Decimal(0)
    actual_sum: int = 0
    points: int = 0

    def __add__(self, other: MethodScore) -> MethodScore:
        return MethodScore(
            self.abs_error_sum + other.abs_error_sum,
            self.actual_sum + other.actual_sum,
            self.points + other.points,
        )

    @property
    def mae(self) -> Decimal | None:
        return self.abs_error_sum / self.points if self.points else None

    @property
    def wape(self) -> Decimal | None:
        """Percent; undefined when the pooled actual demand is zero (BT3)."""
        return self.abs_error_sum / self.actual_sum * 100 if self.actual_sum else None


@dataclass(frozen=True, slots=True)
class PairBacktest:
    scores: dict[BacktestMethod, MethodScore]

    @property
    def sufficient(self) -> bool:
        return self.scores[PRIMARY_METHOD].points >= MIN_EVALUATED_POINTS


def backtest_origins(as_of: date) -> tuple[date, ...]:
    """BT1: D-56, D-49, ..., D-7."""
    return tuple(as_of - timedelta(days=ORIGIN_STEP_DAYS * k) for k in range(ORIGIN_COUNT, 0, -1))


def method_adc(baseline: DemandBaseline, method: BacktestMethod) -> Decimal | None:
    if method == "weighted_30_7":
        return baseline.adjusted_adc  # production F6 rule incl. its documented fallbacks
    if method == "adc_30_only":
        return baseline.window_30.adc
    if method == "adc_7_only":
        return baseline.window_7.adc
    raise ValueError(f"unknown backtest method {method!r}")


def backtest_pair(
    records: Sequence[ConsumptionRecord], as_of: date, policy: Policy
) -> PairBacktest:
    """BT1-BT3 for one pair."""
    actuals = observed_by_day(records)
    scores = {m: MethodScore() for m in METHODS}
    for origin in backtest_origins(as_of):
        history = [r for r in records if r.day < origin]
        baseline = compute_demand_baseline(history, origin, policy)
        horizon = [
            actuals[d]
            for step in range(HORIZON_DAYS)
            if (d := origin + timedelta(days=step)) < as_of and d in actuals
        ]
        for method in METHODS:
            forecast = method_adc(baseline, method)
            if forecast is None or not horizon:
                continue
            scores[method] = scores[method] + MethodScore(
                abs_error_sum=sum((abs(Decimal(a) - forecast) for a in horizon), Decimal(0)),
                actual_sum=sum(horizon),
                points=len(horizon),
            )
    return PairBacktest(scores=scores)
