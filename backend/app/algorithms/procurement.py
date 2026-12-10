"""PR1-PR10 procurement recommendation (procurement-1.0.0, DOMAIN_RULES section 12).

Pure: no DB, IO, clock or randomness. Demand, supplier selection (L1), inbound classification
(Q9-Q12) and the stockout date (S2) are reused from the forecast engine; expiry loss comes from
the single projection engine.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.algorithms.enums import (
    AlgorithmVersion,
    DataQualityStatus,
    InboundClassification,
    ProcurementRecommendationStatus,
    ReasonCode,
)
from app.algorithms.forecasting import forecast_stockout, select_supplier_option
from app.algorithms.inventory import inbound_arrivals, usable_lots
from app.algorithms.projection import project_inventory
from app.algorithms.redistribution import ceil_units
from app.algorithms.types import (
    BatchState,
    ConsumptionRecord,
    DomainWarning,
    InboundEvent,
    Policy,
    StockoutForecast,
    SupplierOption,
)


@dataclass(frozen=True, slots=True)
class ProcurementRecommendation:
    as_of: date
    recommendation_status: ProcurementRecommendationStatus
    lead_time_days: int | None
    lead_time_known: bool
    review_period_days: int
    planning_horizon_days: int
    adjusted_adc: Decimal | None
    forecast_demand: int | None
    safety_stock: int | None
    target_stock: int | None
    usable_available_quantity: int
    qualifying_inbound_quantity: int
    projected_expiry_loss: int | None
    net_requirement: int | None
    conditional_inbound_quantity: int
    net_requirement_if_conditional_received: int | None
    supplier: SupplierOption | None
    pack_size: int | None
    minimum_order_quantity: int | None
    suggested_order_quantity: int | None
    estimated_arrival_date: date | None
    projected_stockout_date: date | None
    stockout_before_supplier_arrival: bool
    data_quality_status: DataQualityStatus
    reason_codes: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]
    algorithm_version: AlgorithmVersion = AlgorithmVersion.PROCUREMENT


def recommend_procurement(
    *,
    as_of: date,
    batches: Sequence[BatchState],
    consumption: Sequence[ConsumptionRecord],
    inbound: Sequence[InboundEvent],
    supplier_options: Sequence[SupplierOption],
    policy: Policy,
) -> ProcurementRecommendation:
    """PR1-PR10 for one (facility, medicine) pair on `as_of`."""
    forecast = forecast_stockout(
        as_of=as_of,
        batches=batches,
        consumption=consumption,
        inbound=inbound,
        supplier_options=supplier_options,
        policy=policy,
    )
    return recommend_procurement_from_forecast(
        as_of=as_of,
        batches=batches,
        supplier_options=supplier_options,
        policy=policy,
        forecast=forecast,
    )


def recommend_procurement_from_forecast(
    *,
    as_of: date,
    batches: Sequence[BatchState],
    supplier_options: Sequence[SupplierOption],
    policy: Policy,
    forecast: StockoutForecast,
) -> ProcurementRecommendation:
    """Procurement-specific work that reuses an already-computed compatible stockout forecast.

    Inbound stock comes from `forecast.inbound`, so it is classified exactly once.
    """
    demand = forecast.demand
    adc = demand.adjusted_adc
    usable_available = forecast.quantities.usable_available_quantity
    warnings: list[DomainWarning] = list(forecast.warnings)  # includes LEAD_TIME_UNKNOWN (PR1)
    reasons: list[ReasonCode] = list(demand.reason_codes)

    # PR1 / PR2: L1 option; unknown lead time sizes the quantity only, never an arrival date.
    option = select_supplier_option(supplier_options, as_of)
    lead = (
        forecast.lead_time_days
        if forecast.lead_time_days is not None
        else (policy.unknown_lead_time_days)
    )
    planning_horizon = lead + policy.review_period_days
    horizon_end = as_of + timedelta(days=planning_horizon)

    # PR4 / PR7: qualifying (confirmed) inbound versus conditional (approved, undispatched).
    qualifying = sum(
        c.event.quantity
        for c in forecast.inbound
        if c.counted and as_of <= c.event.expected_arrival_date < horizon_end
    )
    conditional = sum(
        c.event.quantity
        for c in forecast.inbound
        if c.classification is InboundClassification.CONDITIONAL
    )

    arrival = as_of + timedelta(days=lead) if forecast.lead_time_known else None  # PR10
    stockout = forecast.projected_stockout_date
    stockout_first = (
        forecast.lead_time_known
        and stockout is not None
        and stockout < as_of + timedelta(days=lead)
    )  # PR9
    if stockout_first:
        reasons.append(ReasonCode.PROCUREMENT_CANNOT_ARRIVE_BEFORE_STOCKOUT)

    pack = option.pack_size if option else None
    moq = option.minimum_order_quantity if option else None

    forecast_demand: int | None = None
    safety_stock: int | None = None
    target: int | None = None
    expiry_loss: int | None = None
    net: int | None = None
    net_if_conditional: int | None = None
    suggested: int | None = None
    status = ProcurementRecommendationStatus.NOT_COMPUTABLE  # PR10: adc undefined

    if adc is not None:
        # PR3
        forecast_demand = ceil_units(adc * planning_horizon)
        safety_stock = ceil_units(adc * policy.safety_buffer_days)
        target = forecast_demand + safety_stock
        # PR5: stock that expires unused inside the planning horizon is not supply.
        projection = project_inventory(
            as_of=as_of,
            horizon_days=planning_horizon,
            lots=usable_lots(batches, as_of),
            arrivals=inbound_arrivals(forecast.inbound),
            daily_demand=adc,
        )
        expiry_loss = ceil_units(projection.total_expired_residual)
        # PR6 / PR7
        net = max(0, target - usable_available - qualifying + expiry_loss)
        net_if_conditional = max(0, net - conditional)
        suggested = net
        if option is None:  # PR8: nothing to round against
            warnings.append(
                DomainWarning(
                    ReasonCode.SUPPLIER_PACK_DATA_UNAVAILABLE,
                    "No active supplier option; the suggested quantity equals the raw "
                    "requirement (no pack size or minimum order applied).",
                )
            )
        elif net == 0:
            suggested = 0
        else:
            floor_qty = max(net, moq or 0)
            pack_size = pack or 1
            suggested = -(-floor_qty // pack_size) * pack_size
            if floor_qty > net:
                reasons.append(ReasonCode.MOQ_APPLIED)
            if suggested != floor_qty:
                reasons.append(ReasonCode.PACK_ROUNDING_APPLIED)
        status = (
            ProcurementRecommendationStatus.ORDER_RECOMMENDED
            if net > 0
            else ProcurementRecommendationStatus.NO_ORDER_NEEDED
        )

    return ProcurementRecommendation(
        as_of=as_of,
        recommendation_status=status,
        lead_time_days=forecast.lead_time_days,
        lead_time_known=forecast.lead_time_known,
        review_period_days=policy.review_period_days,
        planning_horizon_days=planning_horizon,
        adjusted_adc=adc,
        forecast_demand=forecast_demand,
        safety_stock=safety_stock,
        target_stock=target,
        usable_available_quantity=usable_available,
        qualifying_inbound_quantity=qualifying,
        projected_expiry_loss=expiry_loss,
        net_requirement=net,
        conditional_inbound_quantity=conditional,
        net_requirement_if_conditional_received=net_if_conditional,
        supplier=option,
        pack_size=pack,
        minimum_order_quantity=moq,
        suggested_order_quantity=suggested,
        estimated_arrival_date=arrival,
        projected_stockout_date=stockout,
        stockout_before_supplier_arrival=stockout_first,
        data_quality_status=demand.data_quality_status,
        reason_codes=tuple(dict.fromkeys(reasons)),
        warnings=tuple({w.code: w for w in warnings}.values()),
    )
