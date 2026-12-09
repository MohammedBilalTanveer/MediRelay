"""PR1-PR10 procurement engine (hand-calculated expectations).

Common setup: as_of = D = 2026-12-07, Policy() defaults (review 7, safety buffer 7), demand 10/day
for 90 observed days (adjusted_adc == 10), supplier lead time 10 days -> planning horizon 17,
forecast_demand 170, safety_stock 70, target_stock 240.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    DataQualityStatus,
    InboundSourceType,
    ProcurementRecommendationStatus,
    ReasonCode,
    ShipmentStatus,
    TransferStatus,
)
from app.algorithms.forecasting import forecast_stockout
from app.algorithms.procurement import (
    ProcurementRecommendation,
    recommend_procurement,
    recommend_procurement_from_forecast,
)
from app.algorithms.types import (
    BatchState,
    ConsumptionRecord,
    InboundEvent,
    Policy,
    SupplierOption,
)

D = date(2026, 12, 7)
R = ReasonCode
S = ProcurementRecommendationStatus


def day(n: int) -> date:
    return D + timedelta(days=n)


def demand(rate: int, days: int = 90) -> list[ConsumptionRecord]:
    return [
        ConsumptionRecord(day(-o), rate, ConsumptionDataStatus.OBSERVED) for o in range(1, days + 1)
    ]


def supplier(
    lead: int = 10, pack: int | None = None, moq: int | None = None, code: str = "SUP-A"
) -> SupplierOption:
    return SupplierOption(f"id-{code}", code, True, lead, day(-365), None, moq, pack)


def batch(bid: str, units: int, exp: int, *, reserved: int = 0) -> BatchState:
    return BatchState(bid, f"N-{bid}", day(exp), units, reserved, BatchStatus.AVAILABLE)


def shipment(status: ShipmentStatus, qty: int, arrival: int) -> InboundEvent:
    return InboundEvent(
        InboundSourceType.SUPPLIER_SHIPMENT,
        f"s-{status.value}-{arrival}",
        "SHP",
        qty,
        day(arrival),
        shipment_status=status,
    )


def transfer(status: TransferStatus, qty: int, arrival: int) -> InboundEvent:
    return InboundEvent(
        InboundSourceType.TRANSFER,
        f"t-{status.value}",
        "TRF",
        qty,
        day(arrival),
        transfer_status=status,
        expires_on=day(300),
        lot_key=f"b-{status.value}",
    )


def run(
    batches: list[BatchState] | None = None,
    *,
    rate: int | None = 10,
    inbound: list[InboundEvent] | None = None,
    options: list[SupplierOption] | None = None,
    consumption: list[ConsumptionRecord] | None = None,
) -> ProcurementRecommendation:
    return recommend_procurement(
        as_of=D,
        batches=batches if batches is not None else [batch("a", 100, 300)],
        consumption=consumption
        if consumption is not None
        else (demand(rate) if rate is not None else []),
        inbound=inbound or [],
        supplier_options=options if options is not None else [supplier()],
        policy=Policy(),
    )


def test_net_requirement_hand_calculation() -> None:
    r = run(options=[supplier(10)])
    assert r.planning_horizon_days == 17 and r.review_period_days == 7
    assert (r.forecast_demand, r.safety_stock, r.target_stock) == (170, 70, 240)
    assert r.usable_available_quantity == 100
    assert r.qualifying_inbound_quantity == 0 and r.projected_expiry_loss == 0
    assert r.net_requirement == 140  # 240 - 100
    assert r.suggested_order_quantity == 140  # no pack, no MOQ
    assert r.recommendation_status is S.ORDER_RECOMMENDED
    assert r.estimated_arrival_date == day(10)
    assert r.lead_time_known and r.lead_time_days == 10
    assert r.supplier is not None and r.supplier.supplier_code == "SUP-A"
    assert r.algorithm_version.value == "procurement-1.0.0"


def test_reserved_units_are_not_available() -> None:
    r = run([batch("a", 100, 300, reserved=40)])
    assert r.usable_available_quantity == 60
    assert r.net_requirement == 180


def test_pack_rounding_up_only() -> None:
    r = run(options=[supplier(10, pack=25)])
    assert r.net_requirement == 140
    assert r.suggested_order_quantity == 150
    assert R.PACK_ROUNDING_APPLIED in r.reason_codes and R.MOQ_APPLIED not in r.reason_codes
    exact = run(options=[supplier(10, pack=20)])
    assert exact.suggested_order_quantity == 140
    assert R.PACK_ROUNDING_APPLIED not in exact.reason_codes


def test_moq_then_pack_rounding() -> None:
    moq_only = run(options=[supplier(10, pack=25, moq=200)])
    assert moq_only.suggested_order_quantity == 200
    assert R.MOQ_APPLIED in moq_only.reason_codes
    assert R.PACK_ROUNDING_APPLIED not in moq_only.reason_codes
    both = run(options=[supplier(10, pack=50, moq=160)])
    assert both.suggested_order_quantity == 200  # max(140, 160) = 160 -> ceil to 50s = 200
    assert {R.MOQ_APPLIED, R.PACK_ROUNDING_APPLIED} <= set(both.reason_codes)
    assert both.pack_size == 50 and both.minimum_order_quantity == 160
    assert both.net_requirement == 140  # raw is always preserved


def test_moq_does_not_force_an_order_when_no_net_requirement() -> None:
    r = run([batch("a", 5000, 300)], options=[supplier(10, pack=25, moq=200)])
    assert r.net_requirement == 0
    assert r.suggested_order_quantity == 0
    assert r.recommendation_status is S.NO_ORDER_NEEDED


def test_supplier_selection_uses_minimum_lead_time_then_code() -> None:
    r = run(
        options=[supplier(14, code="SUP-A"), supplier(10, code="SUP-C"), supplier(10, code="SUP-B")]
    )
    assert r.supplier is not None and r.supplier.supplier_code == "SUP-B"
    assert r.lead_time_days == 10
    inactive = SupplierOption("x", "SUP-X", False, 2, day(-5))
    ignored = run(options=[inactive, supplier(14)])
    assert ignored.lead_time_days == 14
    future = SupplierOption("y", "SUP-Y", True, 3, day(1))  # not effective yet (L1)
    assert run(options=[future, supplier(14)]).lead_time_days == 14


def test_unknown_lead_time_sizes_quantity_but_never_gives_an_arrival_date() -> None:
    r = run(options=[])
    assert not r.lead_time_known and r.lead_time_days is None
    assert r.planning_horizon_days == 37  # policy fallback 30 + review 7
    assert (r.forecast_demand, r.target_stock) == (370, 440)
    assert r.net_requirement == 340
    assert r.suggested_order_quantity == 340  # raw: nothing to round against
    assert r.estimated_arrival_date is None
    assert r.supplier is None and r.pack_size is None and r.minimum_order_quantity is None
    codes = {w.code for w in r.warnings}
    assert {R.LEAD_TIME_UNKNOWN, R.SUPPLIER_PACK_DATA_UNAVAILABLE} <= codes
    assert not r.stockout_before_supplier_arrival  # cannot compare against an unknown arrival


def test_only_confirmed_inbound_inside_the_planning_horizon_qualifies() -> None:
    inbound = [
        shipment(ShipmentStatus.CONFIRMED, 100, 5),  # counts
        shipment(ShipmentStatus.DELAYED, 20, 16),  # counts (D+16 < D+17)
        shipment(ShipmentStatus.CONFIRMED, 500, 17),  # on/after D+17: outside the horizon
        shipment(ShipmentStatus.PLANNED, 500, 3),  # proposed: never
        shipment(ShipmentStatus.CONFIRMED, 500, -1),  # overdue: never
        transfer(TransferStatus.DISPATCHED_SIMULATED, 30, 4),  # in transit: counts
        transfer(TransferStatus.PROPOSED, 500, 2),
    ]
    r = run(inbound=inbound)
    assert r.qualifying_inbound_quantity == 150
    assert r.net_requirement == 0  # 240 - 100 - 150 = -10 -> 0
    assert R.INBOUND_OVERDUE in {w.code for w in r.warnings}


def test_conditional_inbound_is_shown_separately_and_never_replaces_the_baseline() -> None:
    r = run(inbound=[transfer(TransferStatus.APPROVED, 60, 3)])
    assert r.qualifying_inbound_quantity == 0
    assert r.conditional_inbound_quantity == 60
    assert r.net_requirement == 140
    assert r.net_requirement_if_conditional_received == 80
    big = run(inbound=[transfer(TransferStatus.APPROVED, 900, 3)])
    assert big.net_requirement == 140 and big.net_requirement_if_conditional_received == 0


def test_projected_expiry_loss_is_not_supply() -> None:
    # 100 units expire on D+3: 30 consumed first (days 0-2), 70 wasted. net = 240 - 100 + 70.
    r = run([batch("a", 100, 3)])
    assert r.projected_expiry_loss == 70
    assert r.net_requirement == 210


def test_zero_demand_and_zero_stock_do_not_divide_or_fabricate() -> None:
    r = run([], rate=0)
    assert r.adjusted_adc == 0
    assert (r.forecast_demand, r.safety_stock, r.target_stock) == (0, 0, 0)
    assert r.net_requirement == 0 and r.suggested_order_quantity == 0
    assert r.recommendation_status is S.NO_ORDER_NEEDED
    assert r.projected_stockout_date is None and not r.stockout_before_supplier_arrival
    assert R.ZERO_OBSERVED_DEMAND in r.reason_codes


def test_unknown_demand_is_not_computable() -> None:
    r = run(rate=None)
    assert r.recommendation_status is S.NOT_COMPUTABLE
    assert r.adjusted_adc is None
    assert r.forecast_demand is None and r.target_stock is None and r.net_requirement is None
    assert r.suggested_order_quantity is None and r.net_requirement_if_conditional_received is None
    assert r.projected_expiry_loss is None
    assert r.usable_available_quantity == 100  # facts are still reported
    assert r.data_quality_status is DataQualityStatus.INSUFFICIENT
    assert R.INSUFFICIENT_DEMAND_HISTORY in r.reason_codes
    assert r.projected_stockout_date is None


def test_limited_history_still_computes_but_is_flagged_limited() -> None:
    short = demand(10, days=10)  # only the last 10 days observed -> adc_7_only
    r = run(consumption=short)
    assert r.recommendation_status is S.ORDER_RECOMMENDED
    assert r.data_quality_status is DataQualityStatus.LIMITED
    assert R.MEDIUM_WINDOW_INSUFFICIENT in {w.code for w in r.warnings}


def test_stockout_before_supplier_arrival_points_to_redistribution() -> None:
    # 20 units at 10/day -> stockout D+2, lead time 10 -> cannot arrive in time (PR9).
    r = run([batch("a", 20, 300)])
    assert r.projected_stockout_date == day(2)
    assert r.stockout_before_supplier_arrival
    assert R.PROCUREMENT_CANNOT_ARRIVE_BEFORE_STOCKOUT in r.reason_codes
    comfortable = run([batch("a", 5000, 300)])
    assert not comfortable.stockout_before_supplier_arrival
    assert R.PROCUREMENT_CANNOT_ARRIVE_BEFORE_STOCKOUT not in comfortable.reason_codes


def test_no_order_needed_when_stock_covers_target() -> None:
    r = run([batch("a", 240, 300)])
    assert r.net_requirement == 0
    assert r.recommendation_status is S.NO_ORDER_NEEDED
    assert r.suggested_order_quantity == 0


def test_forecast_based_helper_matches_compatible_wrapper() -> None:
    batches = [batch("a", 100, 300)]
    consumption_rows = demand(10)
    options = [supplier(10, pack=25, moq=200)]
    policy = Policy()
    wrapped = recommend_procurement(
        as_of=D,
        batches=batches,
        consumption=consumption_rows,
        inbound=[],
        supplier_options=options,
        policy=policy,
    )
    forecast = forecast_stockout(
        as_of=D,
        batches=batches,
        consumption=consumption_rows,
        inbound=[],
        supplier_options=options,
        policy=policy,
    )
    reused = recommend_procurement_from_forecast(
        as_of=D,
        batches=batches,
        inbound=[],
        supplier_options=options,
        policy=policy,
        forecast=forecast,
    )
    assert reused == wrapped
