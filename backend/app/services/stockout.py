"""StockoutForecast -> API shapes (API_CONTRACT §3.7). Only rounding and formatting here."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.algorithms.enums import ConsumptionDataStatus, StockoutRiskLevel
from app.algorithms.types import ConsumptionRecord, Policy, StockoutForecast
from app.repositories.analytics_inputs import HISTORY_WINDOW_DAYS
from app.schemas.forecast import (
    Demand,
    DemandWeights,
    HistoryDay,
    InboundOut,
    ProjectionDayOut,
    Quantities,
    StockoutRiskRow,
)
from app.schemas.refs import FacilityRef, MedicineRef

_TWO_DP = Decimal("0.01")


def dp2(value: Decimal) -> float:
    return float(value.quantize(_TWO_DP, rounding=ROUND_HALF_UP))


def dp2_opt(value: Decimal | None) -> float | None:
    return None if value is None else dp2(value)


def risk_row(f: StockoutForecast, facility: FacilityRef, medicine: MedicineRef) -> StockoutRiskRow:
    return StockoutRiskRow(
        facility=facility,
        medicine=medicine,
        usable_available_quantity=f.quantities.usable_available_quantity,
        adjusted_adc=dp2_opt(f.demand.adjusted_adc),
        days_of_cover=dp2_opt(f.days_of_cover),
        projected_stockout_date=f.projected_stockout_date,
        days_until_stockout=f.days_until_stockout,
        lead_time_days=f.lead_time_days,
        lead_time_known=f.lead_time_known,
        risk_level=f.risk_level,
        data_quality_status=f.demand.data_quality_status,
        reason_codes=[str(c) for c in f.reason_codes],
    )


def quantities(f: StockoutForecast) -> Quantities:
    q = f.quantities
    return Quantities(
        on_hand_total=q.on_hand_total,
        usable_quantity=q.usable_quantity,
        reserved_quantity=q.reserved_quantity,
        usable_available_quantity=q.usable_available_quantity,
        blocked_quantity=q.blocked_quantity,
        expired_quantity=q.expired_quantity,
    )


def demand(f: StockoutForecast, policy: Policy) -> Demand:
    d = f.demand
    return Demand(
        adc_7=dp2_opt(d.window_7.adc),
        adc_30=dp2_opt(d.window_30.adc),
        adc_90=dp2_opt(d.window_90.adc),
        observed_days_7=d.window_7.observed_days,
        observed_days_30=d.window_30.observed_days,
        observed_days_90=d.window_90.observed_days,
        imputed_days_30=d.window_30.imputed_days,
        missing_days_30=d.window_30.missing_days,
        completeness_30=dp2(d.window_30.completeness),
        adjusted_adc=dp2_opt(d.adjusted_adc),
        method=d.method,
        weights=DemandWeights(adc_30=float(policy.adc_weight_30), adc_7=float(policy.adc_weight_7)),
    )


def history(records: tuple[ConsumptionRecord, ...], as_of: date) -> list[HistoryDay]:
    """One entry per day of `[as_of-90, as_of-1]`; no record or duplicates -> missing (F2, F4)."""
    by_day: dict[date, list[ConsumptionRecord]] = defaultdict(list)
    for record in records:
        by_day[record.day].append(record)
    days: list[HistoryDay] = []
    for offset in range(HISTORY_WINDOW_DAYS, 0, -1):
        day = as_of - timedelta(days=offset)
        found = by_day.get(day, [])
        if len(found) != 1 or found[0].data_status is ConsumptionDataStatus.MISSING:
            days.append(
                HistoryDay(date=day, quantity=None, data_status=ConsumptionDataStatus.MISSING)
            )
        else:
            days.append(
                HistoryDay(date=day, quantity=found[0].quantity, data_status=found[0].data_status)
            )
    return days


def projection(f: StockoutForecast) -> list[ProjectionDayOut]:
    if f.projection is None:
        return []
    return [
        ProjectionDayOut(
            date=p.day,
            opening_available=dp2(p.opening_available),
            arrivals=dp2(p.arrivals),
            expired=dp2(p.expired),
            consumed=dp2(p.consumed),
            unmet=dp2(p.unmet),
            closing_available=dp2(p.closing_available),
        )
        for p in f.projection.days
    ]


def inbound(f: StockoutForecast) -> list[InboundOut]:
    result: list[InboundOut] = []
    for c in f.inbound:
        e = c.event
        status = e.shipment_status or e.transfer_status
        result.append(
            InboundOut(
                source_type=e.source_type,
                source_id=uuid.UUID(e.source_id),
                reference_code=e.reference_code,
                quantity=e.quantity,
                expected_arrival_date=e.expected_arrival_date,
                status=str(status) if status is not None else "unknown",
                classification=c.classification,
                counted=c.counted,
            )
        )
    return result


_RISK_PHRASE = {
    StockoutRiskLevel.CRITICAL: "critical",
    StockoutRiskLevel.HIGH: "high",
    StockoutRiskLevel.MEDIUM: "medium",
    StockoutRiskLevel.LOW: "low",
    StockoutRiskLevel.UNKNOWN: "unknown",
}


def explanation(f: StockoutForecast, facility: FacilityRef, medicine: MedicineRef) -> str:
    """Template over result fields only (DOMAIN_RULES §17): no free-generated numbers."""
    unit = medicine.base_unit
    parts = [
        f"{medicine.name} {medicine.strength} at {facility.name}: "
        f"{f.quantities.usable_available_quantity} {unit} usable and available."
    ]
    adc = f.demand.adjusted_adc
    if adc is None:
        parts.append(
            "Demand history is insufficient for a baseline, so no stockout date is projected."
        )
    else:
        parts.append(f"Adjusted average daily consumption is {dp2(adc)} {unit}/day.")
        if f.projected_stockout_date is not None and f.days_until_stockout is not None:
            parts.append(
                f"Stock is projected to run out on {f.projected_stockout_date.isoformat()} "
                f"({f.days_until_stockout} days from {f.as_of.isoformat()})."
            )
        else:
            parts.append(f"No stockout is projected within {f.effective_horizon_days} days.")
    if f.lead_time_known and f.lead_time_days is not None:
        parts.append(f"Replenishment lead time is {f.lead_time_days} days.")
    else:
        parts.append("No active supplier lead time is on record.")
    parts.append(f"Risk level: {_RISK_PHRASE[f.risk_level]}.")
    return " ".join(parts)
