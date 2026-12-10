"""Supplier option selection (L1) and stockout forecast (S1-S6, forecast-baseline-1.0.0)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal

from app.algorithms.demand import compute_demand_baseline
from app.algorithms.enums import ReasonCode, StockoutRiskLevel
from app.algorithms.inventory import (
    classify_inbound,
    inbound_arrivals,
    quantity_breakdown,
    usable_lots,
)
from app.algorithms.projection import project_inventory
from app.algorithms.types import (
    BatchState,
    ClassifiedInbound,
    ConsumptionRecord,
    DomainWarning,
    InboundEvent,
    Policy,
    ProjectionResult,
    StockoutForecast,
    SupplierOption,
)

MIN_HORIZON_DAYS = 7
MAX_HORIZON_DAYS = 180

_RISK_RANK = {
    StockoutRiskLevel.CRITICAL: 0,
    StockoutRiskLevel.HIGH: 1,
    StockoutRiskLevel.MEDIUM: 2,
    StockoutRiskLevel.UNKNOWN: 3,
    StockoutRiskLevel.LOW: 4,
}


def select_supplier_option(options: Sequence[SupplierOption], as_of: date) -> SupplierOption | None:
    """L1 - active supplier, effective on `as_of`; min lead time, tie by supplier_code asc."""
    eligible = [
        o
        for o in options
        if o.supplier_active
        and o.effective_from <= as_of
        and (o.effective_to is None or as_of <= o.effective_to)
    ]
    if not eligible:
        return None
    return min(eligible, key=lambda o: (o.lead_time_days, o.supplier_code))


def risk_sort_key(
    risk_level: StockoutRiskLevel,
    days_until_stockout: int | None,
    facility_code: str,
    medicine_code: str,
) -> tuple[int, int, int, str, str]:
    """S6 - critical > high > medium > unknown > low; days ascending, None last; then codes."""
    return (
        _RISK_RANK[risk_level],
        1 if days_until_stockout is None else 0,
        days_until_stockout or 0,
        facility_code,
        medicine_code,
    )


def _dedupe_codes(codes: Sequence[ReasonCode]) -> tuple[ReasonCode, ...]:
    seen: list[ReasonCode] = []
    for code in codes:
        if code not in seen:
            seen.append(code)
    return tuple(seen)


def _dedupe_warnings(warnings: Sequence[DomainWarning]) -> tuple[DomainWarning, ...]:
    seen: dict[ReasonCode, DomainWarning] = {}
    for warning in warnings:
        seen.setdefault(warning.code, warning)
    return tuple(seen.values())


@dataclass(frozen=True, slots=True)
class _LeadTime:
    """S3 - the lead time used for risk, and the supplier lead time reported (None if unknown)."""

    for_risk: int
    reported: int | None


def _lead_time(option: SupplierOption | None, policy: Policy) -> _LeadTime:
    if option is None:
        return _LeadTime(policy.unknown_lead_time_days, None)
    return _LeadTime(option.lead_time_days, option.lead_time_days)


def _forecast_warnings(
    demand_warnings: Sequence[DomainWarning],
    classified: Sequence[ClassifiedInbound],
    *,
    lead_time_known: bool,
) -> list[DomainWarning]:
    """Demand warnings first, then overdue inbound (Q12), then the S3 lead-time fallback."""
    warnings = list(demand_warnings)
    if any(ReasonCode.INBOUND_OVERDUE in c.reason_codes for c in classified):
        warnings.append(
            DomainWarning(
                ReasonCode.INBOUND_OVERDUE,
                "Confirmed inbound past its expected arrival date was not counted (Q12).",
            )
        )
    if not lead_time_known:
        warnings.append(
            DomainWarning(
                ReasonCode.LEAD_TIME_UNKNOWN,
                "No active supplier lead time; using the policy fallback (S3).",
            )
        )
    return warnings


def classify_stockout_risk(
    *,
    days_until: int | None,
    usable_available: int,
    reorder_point: int,
    lead_time_days: int,
    buffer_days: int,
    critical_window_days: int,
) -> tuple[StockoutRiskLevel, tuple[ReasonCode, ...]]:
    """S4/S5 - the first matching rule wins; its reason codes are listed in API order."""
    if days_until is not None:
        if days_until <= critical_window_days:
            if days_until < lead_time_days:
                return StockoutRiskLevel.CRITICAL, (
                    ReasonCode.STOCKOUT_WITHIN_CRITICAL_WINDOW,
                    ReasonCode.STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE,
                )
            return StockoutRiskLevel.CRITICAL, (ReasonCode.STOCKOUT_WITHIN_CRITICAL_WINDOW,)
        if days_until < lead_time_days:
            return StockoutRiskLevel.CRITICAL, (ReasonCode.STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE,)
        if days_until <= lead_time_days + buffer_days:
            return StockoutRiskLevel.HIGH, (ReasonCode.STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER,)
    below_reorder_point = usable_available < reorder_point
    if days_until is None and not below_reorder_point:
        return StockoutRiskLevel.LOW, (ReasonCode.NO_STOCKOUT_WITHIN_HORIZON,)
    codes: list[ReasonCode] = []
    if days_until is not None:
        codes.append(ReasonCode.STOCKOUT_WITHIN_HORIZON)
    if below_reorder_point:
        codes.append(ReasonCode.BELOW_REORDER_POINT)
    return StockoutRiskLevel.MEDIUM, tuple(codes)


@dataclass(frozen=True, slots=True)
class _Assessment:
    """Projection-derived fields; `_UNASSESSED` when demand is unknown (S2)."""

    projection: ProjectionResult | None
    days_of_cover: Decimal | None
    stockout_date: date | None
    days_until: int | None
    reorder_point: int | None
    risk: StockoutRiskLevel
    reason_codes: tuple[ReasonCode, ...]


_UNASSESSED = _Assessment(None, None, None, None, None, StockoutRiskLevel.UNKNOWN, ())


def _assess(
    *,
    adc: Decimal,
    as_of: date,
    batches: Sequence[BatchState],
    classified: Sequence[ClassifiedInbound],
    usable_available: int,
    lead_time_days: int,
    effective_horizon: int,
    policy: Policy,
) -> _Assessment:
    """Project stock with known demand, then derive cover, stockout date and risk (S1, S4, S5)."""
    buffer_days = policy.safety_buffer_days
    arrivals = inbound_arrivals(classified)
    projection = project_inventory(
        as_of=as_of,
        horizon_days=effective_horizon,
        lots=usable_lots(batches, as_of),
        arrivals=arrivals,
        daily_demand=adc,
    )
    reorder_point = int(
        (adc * (lead_time_days + buffer_days)).to_integral_value(rounding=ROUND_CEILING)
    )
    days_of_cover: Decimal | None = None
    stockout_date: date | None = None
    if adc > 0:
        days_of_cover = Decimal(usable_available) / adc
        stockout_date = projection.stockout_date
    days_until = None if stockout_date is None else (stockout_date - as_of).days
    risk, risk_codes = classify_stockout_risk(
        days_until=days_until,
        usable_available=usable_available,
        reorder_point=reorder_point,
        lead_time_days=lead_time_days,
        buffer_days=buffer_days,
        critical_window_days=policy.critical_window_days,
    )
    horizon_end = as_of + timedelta(days=effective_horizon)
    if any(a.arrival_date < horizon_end for a in arrivals):
        risk_codes += (ReasonCode.CONFIRMED_INBOUND_APPLIED,)
    return _Assessment(
        projection, days_of_cover, stockout_date, days_until, reorder_point, risk, risk_codes
    )


def forecast_stockout(
    *,
    as_of: date,
    batches: Sequence[BatchState],
    consumption: Sequence[ConsumptionRecord],
    inbound: Sequence[InboundEvent],
    supplier_options: Sequence[SupplierOption],
    policy: Policy,
    horizon_days: int | None = None,
) -> StockoutForecast:
    """S1-S5 stockout forecast over `effective_horizon_days` using the single projection engine.

    Reason codes are API output, in this order: demand codes, risk codes, confirmed inbound
    applied, zero usable stock.
    """
    horizon = horizon_days if horizon_days is not None else policy.forecast_horizon_days
    if not MIN_HORIZON_DAYS <= horizon <= MAX_HORIZON_DAYS:
        raise ValueError(f"horizon_days must be within {MIN_HORIZON_DAYS}..{MAX_HORIZON_DAYS}")

    quantities = quantity_breakdown(batches, as_of)
    demand = compute_demand_baseline(consumption, as_of, policy)
    classified = classify_inbound(inbound, as_of)
    option = select_supplier_option(supplier_options, as_of)
    lead_time = _lead_time(option, policy)
    effective_horizon = max(horizon, lead_time.for_risk + policy.safety_buffer_days)

    adc = demand.adjusted_adc
    assessment = (
        _UNASSESSED
        if adc is None
        else _assess(
            adc=adc,
            as_of=as_of,
            batches=batches,
            classified=classified,
            usable_available=quantities.usable_available_quantity,
            lead_time_days=lead_time.for_risk,
            effective_horizon=effective_horizon,
            policy=policy,
        )
    )
    reasons = [*demand.reason_codes, *assessment.reason_codes]
    if quantities.usable_available_quantity == 0:
        reasons.append(ReasonCode.ZERO_USABLE_STOCK)
    warnings = _forecast_warnings(demand.warnings, classified, lead_time_known=option is not None)

    return StockoutForecast(
        as_of=as_of,
        horizon_days=horizon,
        effective_horizon_days=effective_horizon,
        quantities=quantities,
        demand=demand,
        projection=assessment.projection,
        inbound=classified,
        days_of_cover=assessment.days_of_cover,
        projected_stockout_date=assessment.stockout_date,
        days_until_stockout=assessment.days_until,
        reorder_point=assessment.reorder_point,
        lead_time_days=lead_time.reported,
        lead_time_known=option is not None,
        safety_buffer_days=policy.safety_buffer_days,
        risk_level=assessment.risk,
        reason_codes=_dedupe_codes(reasons),
        warnings=_dedupe_warnings(warnings),
    )
