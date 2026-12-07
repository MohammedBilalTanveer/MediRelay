"""Demand anomaly detection (DOMAIN_RULES §20, anomaly-mad-1.0.0). Pure; `as_of` is a parameter.

Robust z-score (Iglewicz & Hoaglin): z = 0.6745 * (x - median) / MAD over a trailing baseline of
observed days. Only observed days are ever evaluated or used as baseline; data gaps are not
anomalies. Nothing here implies a clinical, outbreak or causal interpretation.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.algorithms.enums import ConsumptionDataStatus, ReasonCode
from app.algorithms.types import ConsumptionRecord

LOOKBACK_DAYS = 30
BASELINE_DAYS = 28
MIN_BASELINE_DAYS = 14
Z_THRESHOLD = Decimal("3.5")
Z_CONSTANT = Decimal("0.6745")
MAD_FLOOR = Decimal("1")


@dataclass(frozen=True, slots=True)
class AnomalyPoint:
    day: date
    observed_quantity: int
    baseline_median: Decimal
    mad: Decimal
    robust_z: Decimal
    deviation_abs: Decimal
    deviation_pct: Decimal | None
    reason_code: ReasonCode


@dataclass(frozen=True, slots=True)
class AnomalyResult:
    points: tuple[AnomalyPoint, ...]
    evaluated_days: int
    baseline_insufficient: bool


def median(values: Sequence[Decimal]) -> Decimal:
    if not values:
        raise ValueError("median of an empty sequence")
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def observed_by_day(records: Sequence[ConsumptionRecord]) -> dict[date, int]:
    """Observed quantity per day; a date with duplicate records is treated as missing (F4)."""
    grouped: dict[date, list[ConsumptionRecord]] = defaultdict(list)
    for record in records:
        grouped[record.day].append(record)
    return {
        day: rows[0].quantity
        for day, rows in grouped.items()
        if len(rows) == 1
        and rows[0].data_status is ConsumptionDataStatus.OBSERVED
        and rows[0].quantity is not None
    }


def detect_anomalies(
    records: Sequence[ConsumptionRecord],
    as_of: date,
    *,
    lookback_days: int = LOOKBACK_DAYS,
    baseline_days: int = BASELINE_DAYS,
    min_baseline_days: int = MIN_BASELINE_DAYS,
    threshold: Decimal = Z_THRESHOLD,
) -> AnomalyResult:
    """A1-A3 for one (facility, medicine) pair; points are returned in date order."""
    observed = observed_by_day(records)
    points: list[AnomalyPoint] = []
    evaluated = 0
    for offset in range(lookback_days, 0, -1):
        day = as_of - timedelta(days=offset)
        if day not in observed:
            continue
        baseline = [
            Decimal(observed[d])
            for back in range(1, baseline_days + 1)
            if (d := day - timedelta(days=back)) in observed
        ]
        if len(baseline) < min_baseline_days:
            continue
        evaluated += 1
        centre = median(baseline)
        mad = median([abs(v - centre) for v in baseline])
        value = Decimal(observed[day])
        deviation = value - centre
        z = Z_CONSTANT * deviation / max(mad, MAD_FLOOR)
        if abs(z) < threshold:
            continue
        points.append(
            AnomalyPoint(
                day=day,
                observed_quantity=observed[day],
                baseline_median=centre,
                mad=mad,
                robust_z=z,
                deviation_abs=deviation,
                deviation_pct=(deviation / centre * 100) if centre != 0 else None,
                reason_code=ReasonCode.DEMAND_SPIKE if z > 0 else ReasonCode.DEMAND_DROP,
            )
        )
    return AnomalyResult(
        points=tuple(points), evaluated_days=evaluated, baseline_insufficient=evaluated == 0
    )


def without_anomalies(
    records: Sequence[ConsumptionRecord], flagged_days: set[date]
) -> tuple[ConsumptionRecord, ...]:
    """A4: the same history with flagged days treated as `missing` (never mutates the input)."""
    return tuple(
        ConsumptionRecord(day=r.day, quantity=None, data_status=ConsumptionDataStatus.MISSING)
        if r.day in flagged_days
        else r
        for r in records
    )
