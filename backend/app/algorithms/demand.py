"""Demand baseline (F1-F8, forecast-baseline-1.0.0). Pure; `as_of` is always a parameter."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from app.algorithms.enums import (
    AdcMethod,
    ConsumptionDataStatus,
    DataQualityStatus,
    ReasonCode,
)
from app.algorithms.types import (
    ConsumptionRecord,
    DemandBaseline,
    DomainWarning,
    Policy,
    WindowStats,
)


def _window_stats(
    by_day: dict[date, list[ConsumptionRecord]],
    as_of: date,
    n: int,
    min_observed: int,
    use_imputed: bool,
) -> WindowStats:
    """F1/F2/F4/F5 for one window `[as_of - n, as_of - 1]`."""
    observed = imputed = duplicates = quantity = 0
    for offset in range(1, n + 1):
        records = by_day.get(as_of - timedelta(days=offset), [])
        if len(records) > 1:
            duplicates += 1  # F4: treated as missing
            continue
        if not records:
            continue
        record = records[0]
        if record.data_status is ConsumptionDataStatus.OBSERVED or (
            use_imputed and record.data_status is ConsumptionDataStatus.IMPUTED
        ):
            observed += 1
            quantity += record.quantity or 0
        elif record.data_status is ConsumptionDataStatus.IMPUTED:
            imputed += 1
    adc = Decimal(quantity) / Decimal(observed) if observed and observed >= min_observed else None
    return WindowStats(
        window_days=n,
        observed_days=observed,
        imputed_days=imputed,
        missing_days=n - observed - imputed,
        duplicate_days=duplicates,
        observed_quantity=quantity,
        completeness=Decimal(observed) / Decimal(n),
        adc=adc,
    )


def _exclusion_warnings(w90: WindowStats, use_imputed: bool) -> list[DomainWarning]:
    """F4 and F3: say when duplicate or imputed days were left out of the baseline."""
    warnings: list[DomainWarning] = []
    if w90.duplicate_days > 0:
        warnings.append(
            DomainWarning(
                ReasonCode.DUPLICATE_OBSERVATIONS_EXCLUDED,
                "Dates with duplicate consumption records were treated as missing (F4).",
            )
        )
    if not use_imputed and w90.imputed_days > 0:
        warnings.append(
            DomainWarning(
                ReasonCode.IMPUTED_DAYS_EXCLUDED,
                "Imputed consumption days were excluded from the demand baseline (F3).",
            )
        )
    return warnings


def _select_adc(
    w7: WindowStats, w30: WindowStats, policy: Policy, warnings: list[DomainWarning]
) -> tuple[Decimal | None, AdcMethod, list[ReasonCode]]:
    """F5-F7: weighted 30/7-day average, else whichever window has enough observed days."""
    adjusted: Decimal | None
    reasons: list[ReasonCode] = []
    if w30.adc is not None and w7.adc is not None:
        adjusted = policy.adc_weight_30 * w30.adc + policy.adc_weight_7 * w7.adc
        method = AdcMethod.WEIGHTED_30_7
    elif w30.adc is not None:
        adjusted = w30.adc
        method = AdcMethod.ADC_30_ONLY
        warnings.append(
            DomainWarning(
                ReasonCode.SHORT_WINDOW_INSUFFICIENT,
                "Too few observed days in the 7-day window; using the 30-day average only.",
            )
        )
    elif w7.adc is not None:
        adjusted = w7.adc
        method = AdcMethod.ADC_7_ONLY
        warnings.append(
            DomainWarning(
                ReasonCode.MEDIUM_WINDOW_INSUFFICIENT,
                "Too few observed days in the 30-day window; using the 7-day average only.",
            )
        )
    else:
        adjusted = None
        method = AdcMethod.UNDEFINED
        reasons += [
            ReasonCode.INSUFFICIENT_DEMAND_HISTORY,
            ReasonCode.NO_VALID_POSITIVE_DEMAND_BASELINE,
        ]
    if adjusted is not None and adjusted == 0:
        reasons += [ReasonCode.ZERO_OBSERVED_DEMAND, ReasonCode.NO_VALID_POSITIVE_DEMAND_BASELINE]
    return adjusted, method, reasons


def _quality(
    adjusted: Decimal | None, method: AdcMethod, w30: WindowStats, policy: Policy
) -> DataQualityStatus:
    if adjusted is None:
        return DataQualityStatus.INSUFFICIENT
    if method is AdcMethod.WEIGHTED_30_7 and w30.completeness >= policy.sufficient_completeness_30:
        return DataQualityStatus.SUFFICIENT
    return DataQualityStatus.LIMITED


def compute_demand_baseline(
    records: Sequence[ConsumptionRecord], as_of: date, policy: Policy
) -> DemandBaseline:
    """F1-F8. Missing history is never zero; imputed days only count if the policy says so."""
    earliest = as_of - timedelta(days=90)
    latest = as_of - timedelta(days=1)
    by_day: dict[date, list[ConsumptionRecord]] = defaultdict(list)
    for record in records:
        if earliest <= record.day <= latest:
            by_day[record.day].append(record)

    use_imputed = policy.use_imputed_in_adc
    w7 = _window_stats(by_day, as_of, 7, policy.min_observed_days_7, use_imputed)
    w30 = _window_stats(by_day, as_of, 30, policy.min_observed_days_30, use_imputed)
    w90 = _window_stats(by_day, as_of, 90, policy.min_observed_days_90, use_imputed)

    warnings = _exclusion_warnings(w90, use_imputed)
    adjusted, method, reasons = _select_adc(w7, w30, policy, warnings)
    quality = _quality(adjusted, method, w30, policy)

    return DemandBaseline(
        as_of=as_of,
        window_7=w7,
        window_30=w30,
        window_90=w90,
        adjusted_adc=adjusted,
        method=method,
        data_quality_status=quality,
        reason_codes=tuple(reasons),
        warnings=tuple(warnings),
    )
