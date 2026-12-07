"""F1-F8 demand baseline (hand-calculated expectations)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.algorithms.demand import compute_demand_baseline
from app.algorithms.enums import (
    AdcMethod,
    ConsumptionDataStatus,
    DataQualityStatus,
    ReasonCode,
)
from app.algorithms.types import ConsumptionRecord, Policy

D = date(2026, 12, 7)
OBS = ConsumptionDataStatus.OBSERVED
IMP = ConsumptionDataStatus.IMPUTED


def rec(offset: int, qty: int | None, status: ConsumptionDataStatus = OBS) -> ConsumptionRecord:
    """Record for the day `offset` days before D."""
    return ConsumptionRecord(D - timedelta(days=offset), qty, status)


def span(first: int, last: int, qty: int, skip: Iterable[int] = ()) -> list[ConsumptionRecord]:
    skipped = set(skip)
    return [rec(o, qty) for o in range(first, last + 1) if o not in skipped]


def codes(baseline_warnings: Iterable[object]) -> list[ReasonCode]:
    return [w.code for w in baseline_warnings]  # type: ignore[attr-defined]


def test_full_history_sufficient_weighted_exact() -> None:
    # offsets 1..7 -> 14/day; 8..30 -> 2/day; 31..90 -> 1/day
    records = span(1, 7, 14) + span(8, 30, 2) + span(31, 90, 1)
    b = compute_demand_baseline(records, D, Policy())
    assert b.window_7.adc == Decimal(14)
    assert b.window_30.adc == Decimal("4.8")  # (98 + 46) / 30
    assert b.window_90.observed_quantity == 98 + 46 + 60
    assert b.window_90.adc is not None
    assert b.adjusted_adc == Decimal("7.56")  # 0.7*4.8 + 0.3*14
    assert b.method is AdcMethod.WEIGHTED_30_7
    assert b.data_quality_status is DataQualityStatus.SUFFICIENT
    assert b.reason_codes == ()
    assert b.warnings == ()
    assert b.window_30.completeness == Decimal(1)
    assert (b.window_7.observed_days, b.window_30.observed_days, b.window_90.observed_days) == (
        7,
        30,
        90,
    )


def test_zero_demand_with_sufficient_history() -> None:
    b = compute_demand_baseline(span(1, 90, 0), D, Policy())
    assert b.adjusted_adc == Decimal(0)
    assert b.adjusted_adc is not None
    assert b.method is AdcMethod.WEIGHTED_30_7
    assert b.reason_codes == (
        ReasonCode.ZERO_OBSERVED_DEMAND,
        ReasonCode.NO_VALID_POSITIVE_DEMAND_BASELINE,
    )
    assert b.data_quality_status is DataQualityStatus.SUFFICIENT


def test_only_30_day_window_defined() -> None:
    # W7: offsets 5,6,7 observed = 3 (< 5). W30: 26 observed (>= 20).
    b = compute_demand_baseline(span(1, 30, 10, skip=[1, 2, 3, 4]), D, Policy())
    assert b.window_7.adc is None
    assert b.window_30.adc == Decimal(10)
    assert b.adjusted_adc == Decimal(10)
    assert b.method is AdcMethod.ADC_30_ONLY
    assert codes(b.warnings) == [ReasonCode.SHORT_WINDOW_INSUFFICIENT]
    assert b.data_quality_status is DataQualityStatus.LIMITED
    assert b.reason_codes == ()


def test_only_7_day_window_defined() -> None:
    b = compute_demand_baseline(span(1, 7, 6), D, Policy())
    assert b.window_30.observed_days == 7
    assert b.window_30.adc is None
    assert b.adjusted_adc == Decimal(6)
    assert b.method is AdcMethod.ADC_7_ONLY
    assert codes(b.warnings) == [ReasonCode.MEDIUM_WINDOW_INSUFFICIENT]
    assert b.data_quality_status is DataQualityStatus.LIMITED


def test_no_history_is_undefined_not_zero() -> None:
    b = compute_demand_baseline([], D, Policy())
    assert b.adjusted_adc is None
    assert b.method is AdcMethod.UNDEFINED
    assert b.data_quality_status is DataQualityStatus.INSUFFICIENT
    assert b.reason_codes == (
        ReasonCode.INSUFFICIENT_DEMAND_HISTORY,
        ReasonCode.NO_VALID_POSITIVE_DEMAND_BASELINE,
    )
    assert b.window_30.missing_days == 30
    assert b.window_30.completeness == Decimal(0)


def test_missing_days_lower_observed_days_not_adc() -> None:
    # 3 explicit-missing records inside W30 (offsets 10..12): ADC stays 10, not 270/30 = 9.
    records = span(1, 9, 10) + [rec(o, None, ConsumptionDataStatus.MISSING) for o in (10, 11, 12)]
    records += span(13, 30, 10)
    b = compute_demand_baseline(records, D, Policy())
    assert b.window_30.observed_days == 27
    assert b.window_30.missing_days == 3
    assert b.window_30.observed_quantity == 270
    assert b.window_30.adc == Decimal(10)
    assert b.window_30.completeness == Decimal("0.9")


def test_missing_by_absence_counts_as_missing() -> None:
    b = compute_demand_baseline(span(1, 30, 10, skip=[20, 21]), D, Policy())
    assert (b.window_30.observed_days, b.window_30.missing_days) == (28, 2)


def test_imputed_excluded_with_warning() -> None:
    records = span(1, 19, 10) + [rec(o, 100, IMP) for o in (20, 21, 22)] + span(23, 30, 10)
    b = compute_demand_baseline(records, D, Policy())
    assert b.window_30.observed_days == 27
    assert b.window_30.imputed_days == 3
    assert b.window_30.missing_days == 0
    assert b.window_30.adc == Decimal(10)
    assert codes(b.warnings) == [ReasonCode.IMPUTED_DAYS_EXCLUDED]


def test_imputed_included_when_policy_flag_set() -> None:
    records = span(1, 19, 10) + [rec(o, 100, IMP) for o in (20, 21, 22)] + span(23, 30, 10)
    b = compute_demand_baseline(records, D, Policy(use_imputed_in_adc=True))
    assert b.window_30.observed_days == 30
    assert b.window_30.imputed_days == 0
    assert b.window_30.adc == Decimal(19)  # (270 + 300) / 30
    assert b.window_7.adc == Decimal(10)
    assert b.adjusted_adc == Decimal("16.3")  # 0.7*19 + 0.3*10
    assert b.warnings == ()


def test_duplicate_date_treated_as_missing_with_single_warning() -> None:
    records = [*span(1, 30, 10, skip=[15]), rec(15, 10), rec(15, 20)]
    records += [rec(16, 1)]  # duplicate of offset 16 too, still one warning
    b = compute_demand_baseline(records, D, Policy())
    assert b.window_30.duplicate_days == 2
    assert b.window_30.observed_days == 28
    assert b.window_30.missing_days == 2
    assert b.window_30.adc == Decimal(10)
    assert codes(b.warnings) == [ReasonCode.DUPLICATE_OBSERVATIONS_EXCLUDED]


def test_duplicate_excluded_values_do_not_enter_adc() -> None:
    records = [*span(1, 30, 10, skip=[15]), rec(15, 10), rec(15, 500)]
    b = compute_demand_baseline(records, D, Policy())
    assert b.window_30.duplicate_days == 1
    assert b.window_30.observed_quantity == 290
    assert b.window_30.adc == Decimal(10)


def test_records_on_or_after_as_of_and_before_window_ignored() -> None:
    records = [
        *span(1, 30, 10),
        ConsumptionRecord(D, 1000, OBS),
        ConsumptionRecord(D + timedelta(days=2), 1000, OBS),
        rec(91, 1000),
    ]
    b = compute_demand_baseline(records, D, Policy())
    assert b.window_7.adc == Decimal(10)
    assert b.window_30.adc == Decimal(10)
    assert b.window_90.observed_days == 30
    assert b.window_90.observed_quantity == 300


def test_completeness_boundary_sufficient_vs_limited() -> None:
    def build(missing: list[int]) -> list[ConsumptionRecord]:
        return span(1, 30, 10, skip=missing)

    at_boundary = compute_demand_baseline(build([10, 11, 12]), D, Policy())  # 27/30 = 0.9
    below = compute_demand_baseline(build([10, 11, 12, 13]), D, Policy())  # 26/30
    assert at_boundary.window_30.completeness == Decimal("0.9")
    assert at_boundary.method is AdcMethod.WEIGHTED_30_7
    assert at_boundary.data_quality_status is DataQualityStatus.SUFFICIENT
    assert below.method is AdcMethod.WEIGHTED_30_7
    assert below.data_quality_status is DataQualityStatus.LIMITED


def test_min_observed_days_boundary() -> None:
    # W7 needs 5 observed: exactly 5 defined, 4 undefined.
    five = compute_demand_baseline(span(1, 30, 10, skip=[1, 2]), D, Policy())
    four = compute_demand_baseline(span(1, 30, 10, skip=[1, 2, 3]), D, Policy())
    assert five.window_7.adc == Decimal(10)
    assert four.window_7.adc is None


def test_policy_weights_applied() -> None:
    policy = replace(Policy(), adc_weight_30=Decimal("0.5"), adc_weight_7=Decimal("0.5"))
    records = span(1, 7, 14) + span(8, 30, 2)
    b = compute_demand_baseline(records, D, policy)
    assert b.adjusted_adc == Decimal("9.4")  # 0.5*4.8 + 0.5*14


# --- WA-R1 edge cases -----------------------------------------------------------------------


def test_negative_consumption_rejected() -> None:
    with pytest.raises(ValueError):
        rec(1, -1)


def test_observed_zero_is_zero_demand_but_missing_status_record_is_not() -> None:
    zeros = compute_demand_baseline(span(1, 30, 0), D, Policy())
    assert zeros.adjusted_adc == Decimal(0)
    assert ReasonCode.ZERO_OBSERVED_DEMAND in zeros.reason_codes
    missing = [rec(o, None, ConsumptionDataStatus.MISSING) for o in range(1, 31)]
    b = compute_demand_baseline(missing, D, Policy())
    assert b.adjusted_adc is None
    assert b.method is AdcMethod.UNDEFINED
    assert b.window_30.missing_days == 30
    assert b.window_30.observed_days == 0
    assert ReasonCode.ZERO_OBSERVED_DEMAND not in b.reason_codes
    assert ReasonCode.INSUFFICIENT_DEMAND_HISTORY in b.reason_codes


def test_window_edges_are_yesterday_back_n_days() -> None:
    # F1: W_7 = offsets 1..7. Offset 8 only reaches W_30; offset 0 (as_of) reaches nothing.
    b = compute_demand_baseline([rec(0, 999), rec(7, 7), rec(8, 100)], D, Policy())
    assert b.window_7.observed_quantity == 7
    assert b.window_7.observed_days == 1
    assert b.window_30.observed_quantity == 107
    assert b.window_30.observed_days == 2


def test_same_inputs_same_output_for_frozen_as_of() -> None:
    records = span(1, 90, 4)
    assert compute_demand_baseline(records, D, Policy()) == compute_demand_baseline(
        records, D, Policy()
    )
