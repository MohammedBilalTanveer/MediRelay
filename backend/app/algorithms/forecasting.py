"""Supplier option selection (L1) and stockout forecast (S1-S6, forecast-baseline-1.0.0)."""

from __future__ import annotations

from collections.abc import Sequence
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
    ConsumptionRecord,
    DomainWarning,
    InboundEvent,
    Policy,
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


# S1-S6 are evaluated as one ordered rule table whose reason-code order is API output; kept
# together until a dedicated differential refactor (D-079 exception).
def forecast_stockout(  # noqa: C901
    *,
    as_of: date,
    batches: Sequence[BatchState],
    consumption: Sequence[ConsumptionRecord],
    inbound: Sequence[InboundEvent],
    supplier_options: Sequence[SupplierOption],
    policy: Policy,
    horizon_days: int | None = None,
) -> StockoutForecast:
    """S1-S5 stockout forecast over `effective_horizon_days` using the single projection engine."""
    horizon = horizon_days if horizon_days is not None else policy.forecast_horizon_days
    if not MIN_HORIZON_DAYS <= horizon <= MAX_HORIZON_DAYS:
        raise ValueError(f"horizon_days must be within {MIN_HORIZON_DAYS}..{MAX_HORIZON_DAYS}")

    quantities = quantity_breakdown(batches, as_of)
    demand = compute_demand_baseline(consumption, as_of, policy)
    classified = classify_inbound(inbound, as_of)
    option = select_supplier_option(supplier_options, as_of)

    warnings: list[DomainWarning] = list(demand.warnings)
    if any(ReasonCode.INBOUND_OVERDUE in c.reason_codes for c in classified):
        warnings.append(
            DomainWarning(
                ReasonCode.INBOUND_OVERDUE,
                "Confirmed inbound past its expected arrival date was not counted (Q12).",
            )
        )
    if option is None:
        lead_time_for_risk = policy.unknown_lead_time_days
        lead_time_days: int | None = None
        warnings.append(
            DomainWarning(
                ReasonCode.LEAD_TIME_UNKNOWN,
                "No active supplier lead time; using the policy fallback (S3).",
            )
        )
    else:
        lead_time_for_risk = option.lead_time_days
        lead_time_days = option.lead_time_days

    buffer_days = policy.safety_buffer_days
    effective_horizon = max(horizon, lead_time_for_risk + buffer_days)
    reasons: list[ReasonCode] = list(demand.reason_codes)
    adc = demand.adjusted_adc

    projection = None
    days_of_cover: Decimal | None = None
    stockout_date: date | None = None
    days_until: int | None = None
    reorder_point: int | None = None

    if adc is None:
        risk = StockoutRiskLevel.UNKNOWN
    else:
        arrivals = inbound_arrivals(classified)
        projection = project_inventory(
            as_of=as_of,
            horizon_days=effective_horizon,
            lots=usable_lots(batches, as_of),
            arrivals=arrivals,
            daily_demand=adc,
        )
        reorder_point = int(
            (adc * (lead_time_for_risk + buffer_days)).to_integral_value(rounding=ROUND_CEILING)
        )
        if adc > 0:
            days_of_cover = Decimal(quantities.usable_available_quantity) / adc
            stockout_date = projection.stockout_date
            if stockout_date is not None:
                days_until = (stockout_date - as_of).days

        risk_codes: list[ReasonCode] = []
        if days_until is not None and days_until <= policy.critical_window_days:
            risk = StockoutRiskLevel.CRITICAL
            risk_codes.append(ReasonCode.STOCKOUT_WITHIN_CRITICAL_WINDOW)
            if days_until < lead_time_for_risk:
                risk_codes.append(ReasonCode.STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE)
        elif days_until is not None and days_until < lead_time_for_risk:
            risk = StockoutRiskLevel.CRITICAL
            risk_codes.append(ReasonCode.STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE)
        elif days_until is not None and days_until <= lead_time_for_risk + buffer_days:
            risk = StockoutRiskLevel.HIGH
            risk_codes.append(ReasonCode.STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER)
        elif days_until is not None or quantities.usable_available_quantity < reorder_point:
            risk = StockoutRiskLevel.MEDIUM
            if days_until is not None:
                risk_codes.append(ReasonCode.STOCKOUT_WITHIN_HORIZON)
            if quantities.usable_available_quantity < reorder_point:
                risk_codes.append(ReasonCode.BELOW_REORDER_POINT)
        else:
            risk = StockoutRiskLevel.LOW
            risk_codes.append(ReasonCode.NO_STOCKOUT_WITHIN_HORIZON)
        reasons += risk_codes
        horizon_end = as_of + timedelta(days=effective_horizon)
        if any(a.arrival_date < horizon_end for a in arrivals):
            reasons.append(ReasonCode.CONFIRMED_INBOUND_APPLIED)

    if quantities.usable_available_quantity == 0:
        reasons.append(ReasonCode.ZERO_USABLE_STOCK)

    return StockoutForecast(
        as_of=as_of,
        horizon_days=horizon,
        effective_horizon_days=effective_horizon,
        quantities=quantities,
        demand=demand,
        projection=projection,
        inbound=classified,
        days_of_cover=days_of_cover,
        projected_stockout_date=stockout_date,
        days_until_stockout=days_until,
        reorder_point=reorder_point,
        lead_time_days=lead_time_days,
        lead_time_known=option is not None,
        safety_buffer_days=buffer_days,
        risk_level=risk,
        reason_codes=_dedupe_codes(reasons),
        warnings=_dedupe_warnings(warnings),
    )
