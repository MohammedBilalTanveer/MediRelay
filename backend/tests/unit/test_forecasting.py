"""S1-S6 stockout forecast and L1 supplier selection (hand-calculated expectations).

Common setup: demand 10/day (so adjusted_adc == 10 exactly), one supplier with lead time 10,
Policy() defaults (buffer 7, critical window 7, horizon 30). Hence lead+buffer = 17 and
reorder_point = 170. With U usable units and no inbound, days_until_stockout = floor(U / 10).
"""

from __future__ import annotations

import dataclasses
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import app.algorithms.demand as demand_mod
import app.algorithms.expiry as expiry_mod
import app.algorithms.forecasting as forecasting_mod
import app.algorithms.inventory as inventory_mod
import app.algorithms.projection as projection_mod
from app.algorithms.enums import (
    AdcMethod,
    BatchStatus,
    ConsumptionDataStatus,
    InboundClassification,
    InboundSourceType,
    ReasonCode,
    ShipmentStatus,
    StockoutRiskLevel,
    TransferStatus,
)
from app.algorithms.forecasting import forecast_stockout, risk_sort_key, select_supplier_option
from app.algorithms.types import (
    BatchState,
    ConsumptionRecord,
    InboundEvent,
    Policy,
    StockoutForecast,
    SupplierOption,
)

D = date(2026, 12, 7)
FAR = D + timedelta(days=365)
R = ReasonCode


def day(n: int) -> date:
    return D + timedelta(days=n)


def demand(rate: int = 10) -> list[ConsumptionRecord]:
    return [ConsumptionRecord(day(-o), rate, ConsumptionDataStatus.OBSERVED) for o in range(1, 91)]


def supplier(lead: int | None = 10) -> list[SupplierOption]:
    if lead is None:
        return []
    return [SupplierOption("sup1", "S1", True, lead, date(2020, 1, 1))]


def stock(units: int, reserved: int = 0) -> list[BatchState]:
    if units == 0:
        return []
    return [BatchState("b1", "N1", FAR, units, reserved, BatchStatus.AVAILABLE)]


def run(
    units: int,
    *,
    lead: int | None = 10,
    inbound: list[InboundEvent] | None = None,
    consumption: list[ConsumptionRecord] | None = None,
    horizon: int | None = None,
    reserved: int = 0,
) -> StockoutForecast:
    return forecast_stockout(
        as_of=D,
        batches=stock(units, reserved),
        consumption=demand() if consumption is None else consumption,
        inbound=inbound or [],
        supplier_options=supplier(lead),
        policy=Policy(),
        horizon_days=horizon,
    )


def shipment(sid: str, status: ShipmentStatus, arrival: date, qty: int = 1000) -> InboundEvent:
    return InboundEvent(
        InboundSourceType.SUPPLIER_SHIPMENT, sid, f"SHP-{sid}", qty, arrival,
        shipment_status=status,
    )  # fmt: skip


def transfer(tid: str, status: TransferStatus, arrival: date, qty: int = 1000) -> InboundEvent:
    return InboundEvent(
        InboundSourceType.TRANSFER, tid, f"TRF-{tid}", qty, arrival,
        transfer_status=status, expires_on=FAR, lot_key="L1",
    )  # fmt: skip


# --- zero usable stock (edge case 1) ------------------------------------------------------


def test_zero_usable_stock_is_critical_with_stockout_on_as_of() -> None:
    f = run(0)
    assert f.risk_level is StockoutRiskLevel.CRITICAL
    assert f.projected_stockout_date == D
    assert f.days_until_stockout == 0
    assert f.days_of_cover == Decimal(0)
    assert R.ZERO_USABLE_STOCK in f.reason_codes
    assert R.STOCKOUT_WITHIN_CRITICAL_WINDOW in f.reason_codes
    assert f.quantities.usable_available_quantity == 0


def test_fully_reserved_stock_counts_as_zero_usable() -> None:
    f = run(100, reserved=100)
    assert f.quantities.usable_available_quantity == 0
    assert f.risk_level is StockoutRiskLevel.CRITICAL
    assert R.ZERO_USABLE_STOCK in f.reason_codes


# --- S5 thresholds -------------------------------------------------------------------------


def test_critical_by_critical_window_boundary() -> None:
    f = run(70)  # stockout day 7 <= 7
    assert f.days_until_stockout == 7
    assert f.risk_level is StockoutRiskLevel.CRITICAL
    assert f.reason_codes[-2:] == (
        R.STOCKOUT_WITHIN_CRITICAL_WINDOW,
        R.STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE,
    )


def test_critical_by_stockout_before_lead_time() -> None:
    f = run(80)  # day 8 > 7 but 8 < lead 10
    assert f.days_until_stockout == 8
    assert f.risk_level is StockoutRiskLevel.CRITICAL
    assert f.reason_codes == (R.STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE,)


def test_high_boundaries() -> None:
    at_lead = run(100)  # day 10: not < 10, <= 17
    assert at_lead.risk_level is StockoutRiskLevel.HIGH
    assert at_lead.reason_codes == (R.STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER,)
    at_limit = run(170)  # day 17 == lead + buffer
    assert at_limit.days_until_stockout == 17
    assert at_limit.risk_level is StockoutRiskLevel.HIGH


def test_medium_by_stockout_within_horizon() -> None:
    f = run(180)  # day 18 > 17
    assert f.days_until_stockout == 18
    assert f.risk_level is StockoutRiskLevel.MEDIUM
    assert f.reason_codes == (R.STOCKOUT_WITHIN_HORIZON,)
    last = run(290)  # day 29 is the last in-horizon day (horizon 30)
    assert last.days_until_stockout == 29
    assert last.risk_level is StockoutRiskLevel.MEDIUM


def test_medium_by_below_reorder_point_with_confirmed_inbound() -> None:
    inbound = [shipment("s1", ShipmentStatus.CONFIRMED, day(5), qty=500)]
    f = run(100, inbound=inbound)  # 100 < reorder point 170; inbound prevents stockout
    assert f.reorder_point == 170
    assert f.projected_stockout_date is None
    assert f.risk_level is StockoutRiskLevel.MEDIUM
    assert f.reason_codes == (R.BELOW_REORDER_POINT, R.CONFIRMED_INBOUND_APPLIED)


def test_low_when_no_stockout_in_horizon() -> None:
    f = run(1000)
    assert f.projected_stockout_date is None
    assert f.days_until_stockout is None
    assert f.risk_level is StockoutRiskLevel.LOW
    assert f.reason_codes == (R.NO_STOCKOUT_WITHIN_HORIZON,)
    assert f.days_of_cover == Decimal(100)
    assert f.reorder_point == 170
    assert f.projection is not None


def test_critical_before_replenishment_uses_effective_horizon() -> None:
    f = run(200, lead=40)  # day 20 < 40, > 7
    assert f.effective_horizon_days == 47  # max(30, 40 + 7)
    assert f.risk_level is StockoutRiskLevel.CRITICAL
    assert f.reason_codes == (R.STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE,)
    assert f.reorder_point == 470
    assert f.lead_time_days == 40
    assert f.lead_time_known


def test_days_of_cover_unrounded_and_fractional_adc() -> None:
    assert run(95).days_of_cover == Decimal("9.5")
    f = run(1000, consumption=demand(0))  # zero demand
    assert f.demand.adjusted_adc == Decimal(0)
    assert f.days_of_cover is None
    assert f.projected_stockout_date is None
    assert f.days_until_stockout is None
    assert f.projection is not None
    assert f.reorder_point == 0
    assert f.risk_level is StockoutRiskLevel.LOW
    assert R.ZERO_OBSERVED_DEMAND in f.reason_codes
    assert R.NO_STOCKOUT_WITHIN_HORIZON in f.reason_codes


def test_reorder_point_is_ceiled() -> None:
    # demand: 7 days at 1, rest 0 over W30 -> adc30 = 7/30, adc7 = 1; weighted = 0.7*7/30 + 0.3.
    records = [
        ConsumptionRecord(day(-o), 1 if o <= 7 else 0, ConsumptionDataStatus.OBSERVED)
        for o in range(1, 91)
    ]
    f = run(1000, consumption=records)
    adc = f.demand.adjusted_adc
    assert adc is not None
    # adc ~= 0.46333 -> * 17 = 7.8767 -> ceil 8
    assert f.reorder_point == 8


# --- unknown demand ------------------------------------------------------------------------


def test_unknown_demand_gives_unknown_risk() -> None:
    f = run(500, consumption=[])
    assert f.risk_level is StockoutRiskLevel.UNKNOWN
    assert f.demand.method is AdcMethod.UNDEFINED
    assert f.projection is None
    assert f.days_of_cover is None
    assert f.projected_stockout_date is None
    assert f.days_until_stockout is None
    assert f.reorder_point is None
    assert f.reason_codes == (
        R.INSUFFICIENT_DEMAND_HISTORY,
        R.NO_VALID_POSITIVE_DEMAND_BASELINE,
    )
    assert f.effective_horizon_days == 30


def test_unknown_demand_with_zero_usable_adds_zero_usable_stock() -> None:
    f = run(0, consumption=[])
    assert f.risk_level is StockoutRiskLevel.UNKNOWN
    assert R.ZERO_USABLE_STOCK in f.reason_codes
    assert R.INSUFFICIENT_DEMAND_HISTORY in f.reason_codes


# --- inbound (edge case 5) -----------------------------------------------------------------


def test_only_confirmed_inbound_is_counted() -> None:
    base = run(100)
    assert base.days_until_stockout == 10
    not_counted = [
        transfer("t1", TransferStatus.APPROVED, day(2)),
        transfer("t2", TransferStatus.PROPOSED, day(2)),
        transfer("t3", TransferStatus.DRAFT, day(2)),
        shipment("s1", ShipmentStatus.PLANNED, day(2)),
    ]
    f = run(100, inbound=not_counted)
    assert f.days_until_stockout == 10
    assert R.CONFIRMED_INBOUND_APPLIED not in f.reason_codes
    assert [c.counted for c in f.inbound] == [False] * 4
    assert f.inbound[0].classification is InboundClassification.CONDITIONAL


@pytest.mark.parametrize(
    "event",
    [
        shipment("s1", ShipmentStatus.CONFIRMED, day(2)),
        shipment("s1", ShipmentStatus.DELAYED, day(2)),
        transfer("t1", TransferStatus.DISPATCHED_SIMULATED, day(2)),
    ],
)
def test_confirmed_delayed_and_dispatched_are_counted(event: InboundEvent) -> None:
    f = run(100, inbound=[event])  # +1000 units at D+2 -> 1100 total -> stockout day 110 > 30
    assert f.projected_stockout_date is None
    assert R.CONFIRMED_INBOUND_APPLIED in f.reason_codes
    assert f.risk_level is StockoutRiskLevel.MEDIUM  # still 100 < reorder point 170
    assert f.reason_codes[-2:] == (R.BELOW_REORDER_POINT, R.CONFIRMED_INBOUND_APPLIED)


def test_inbound_outside_effective_horizon_is_not_flagged_applied() -> None:
    f = run(100, inbound=[shipment("s1", ShipmentStatus.CONFIRMED, day(30))])
    assert f.days_until_stockout == 10
    assert R.CONFIRMED_INBOUND_APPLIED not in f.reason_codes


def test_overdue_shipment_not_counted_with_warning() -> None:
    f = run(100, inbound=[shipment("s1", ShipmentStatus.CONFIRMED, day(-1))])
    assert f.days_until_stockout == 10
    assert f.inbound[0].classification is InboundClassification.OVERDUE
    assert [w.code for w in f.warnings] == [R.INBOUND_OVERDUE]
    assert R.CONFIRMED_INBOUND_APPLIED not in f.reason_codes


def test_two_overdue_events_give_one_warning() -> None:
    f = run(
        100,
        inbound=[
            shipment("s1", ShipmentStatus.CONFIRMED, day(-1)),
            shipment("s2", ShipmentStatus.DELAYED, day(-2)),
        ],
    )
    assert [w.code for w in f.warnings] == [R.INBOUND_OVERDUE]


# --- lead time (edge case 6) ---------------------------------------------------------------


def test_unknown_lead_time_uses_fallback() -> None:
    f = run(1000, lead=None)
    assert f.lead_time_days is None
    assert not f.lead_time_known
    assert f.effective_horizon_days == 37  # max(30, 30 + 7)
    assert f.reorder_point == 370
    assert [w.code for w in f.warnings] == [R.LEAD_TIME_UNKNOWN]
    assert f.safety_buffer_days == 7


def test_warnings_deduped_and_ordered_demand_inbound_lead_time() -> None:
    records = [ConsumptionRecord(day(-o), 10, ConsumptionDataStatus.OBSERVED) for o in range(1, 31)]
    records += [ConsumptionRecord(day(-40), 5, ConsumptionDataStatus.IMPUTED)]
    f = run(
        1000,
        lead=None,
        consumption=records,
        inbound=[shipment("s1", ShipmentStatus.CONFIRMED, day(-3))],
    )
    assert [w.code for w in f.warnings] == [
        R.IMPUTED_DAYS_EXCLUDED,
        R.INBOUND_OVERDUE,
        R.LEAD_TIME_UNKNOWN,
    ]


# --- horizon -------------------------------------------------------------------------------


@pytest.mark.parametrize("horizon", [0, 6, 181, -5])
def test_horizon_out_of_range_raises(horizon: int) -> None:
    with pytest.raises(ValueError):
        run(100, horizon=horizon)


def test_horizon_bounds_and_override() -> None:
    assert run(100, horizon=7).effective_horizon_days == 17  # lead 10 + buffer 7
    assert run(100, horizon=180).effective_horizon_days == 180
    f = run(100, horizon=60)
    assert (f.horizon_days, f.effective_horizon_days) == (60, 60)
    assert f.projection is not None
    assert f.projection.horizon_days == 60
    assert run(100).horizon_days == 30


# --- L1 (edge case 17: lead time selection) ------------------------------------------------


def opt(
    code: str,
    lead: int,
    *,
    active: bool = True,
    start: date = date(2026, 1, 1),
    end: date | None = None,
) -> SupplierOption:
    return SupplierOption(f"id-{code}", code, active, lead, start, end)


def test_l1_picks_min_lead_time() -> None:
    chosen = select_supplier_option([opt("A", 20), opt("B", 5), opt("C", 9)], D)
    assert chosen is not None
    assert chosen.supplier_code == "B"


def test_l1_tie_broken_by_supplier_code() -> None:
    chosen = select_supplier_option([opt("Z", 5), opt("M", 5), opt("N", 5)], D)
    assert chosen is not None
    assert chosen.supplier_code == "M"


def test_l1_skips_inactive_suppliers() -> None:
    chosen = select_supplier_option([opt("A", 2, active=False), opt("B", 9)], D)
    assert chosen is not None
    assert chosen.supplier_code == "B"
    assert select_supplier_option([opt("A", 2, active=False)], D) is None


def test_l1_effective_dates_inclusive() -> None:
    assert select_supplier_option([opt("A", 3, start=day(1))], D) is None
    assert select_supplier_option([opt("A", 3, start=D)], D) is not None
    assert select_supplier_option([opt("A", 3, end=day(-1))], D) is None
    assert select_supplier_option([opt("A", 3, end=D)], D) is not None
    assert select_supplier_option([], D) is None


# --- S6 ordering ---------------------------------------------------------------------------


def test_risk_sort_key_ordering() -> None:
    lv = StockoutRiskLevel
    items = [
        (lv.LOW, None, "F1", "M1"),
        (lv.UNKNOWN, None, "F1", "M1"),
        (lv.MEDIUM, 20, "F1", "M1"),
        (lv.HIGH, 12, "F2", "M1"),
        (lv.HIGH, 12, "F1", "M2"),
        (lv.HIGH, 12, "F1", "M1"),
        (lv.CRITICAL, 5, "F9", "M9"),
        (lv.CRITICAL, None, "F1", "M1"),
        (lv.CRITICAL, 0, "F9", "M9"),
        (lv.MEDIUM, None, "F1", "M1"),
    ]
    ordered = sorted(items, key=lambda t: risk_sort_key(*t))
    assert ordered == [
        (lv.CRITICAL, 0, "F9", "M9"),
        (lv.CRITICAL, 5, "F9", "M9"),
        (lv.CRITICAL, None, "F1", "M1"),
        (lv.HIGH, 12, "F1", "M1"),
        (lv.HIGH, 12, "F1", "M2"),
        (lv.HIGH, 12, "F2", "M1"),
        (lv.MEDIUM, 20, "F1", "M1"),
        (lv.MEDIUM, None, "F1", "M1"),
        (lv.UNKNOWN, None, "F1", "M1"),
        (lv.LOW, None, "F1", "M1"),
    ]


# --- WA-R1 edge cases -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("units", "days_until", "risk"),
    [
        (60, 6, StockoutRiskLevel.CRITICAL),  # critical window 7: 6, 7 critical ...
        (70, 7, StockoutRiskLevel.CRITICAL),
        (80, 8, StockoutRiskLevel.CRITICAL),  # ... 8 and 9 critical via < lead time (10)
        (90, 9, StockoutRiskLevel.CRITICAL),
        (100, 10, StockoutRiskLevel.HIGH),  # lead time itself is not "before replenishment"
        (160, 16, StockoutRiskLevel.HIGH),
        (170, 17, StockoutRiskLevel.HIGH),  # lead + buffer = 17 inclusive
        (180, 18, StockoutRiskLevel.MEDIUM),
        (290, 29, StockoutRiskLevel.MEDIUM),  # last day inside the 30-day horizon
    ],
)
def test_s5_boundaries_plus_minus_one(units: int, days_until: int, risk: StockoutRiskLevel) -> None:
    f = run(units)
    assert f.days_until_stockout == days_until
    assert f.risk_level is risk


def test_s5_stockout_on_horizon_boundary_day_is_outside_horizon() -> None:
    f = run(300)  # would stock out on day 30, but the horizon covers days 0..29
    assert f.days_until_stockout is None
    assert f.risk_level is StockoutRiskLevel.LOW


def test_missing_history_is_never_zero_demand() -> None:
    f = run(1000, consumption=[])
    assert f.risk_level is StockoutRiskLevel.UNKNOWN
    assert f.projection is None
    assert f.days_of_cover is None
    assert f.projected_stockout_date is None
    assert f.reorder_point is None
    assert R.ZERO_OBSERVED_DEMAND not in f.reason_codes
    assert R.INSUFFICIENT_DEMAND_HISTORY in f.reason_codes


def test_zero_observed_demand_is_low_with_reasons_not_unknown() -> None:
    f = run(100, consumption=demand(0))
    assert f.risk_level is StockoutRiskLevel.LOW
    assert f.days_of_cover is None
    assert f.projected_stockout_date is None
    assert f.reorder_point == 0
    assert R.ZERO_OBSERVED_DEMAND in f.reason_codes
    assert R.NO_VALID_POSITIVE_DEMAND_BASELINE in f.reason_codes
    assert R.NO_STOCKOUT_WITHIN_HORIZON in f.reason_codes


def test_imputed_days_excluded_from_forecast_demand() -> None:
    records = [ConsumptionRecord(day(-o), 10, ConsumptionDataStatus.OBSERVED) for o in range(1, 91)]
    records[0] = ConsumptionRecord(day(-1), 1000, ConsumptionDataStatus.IMPUTED)
    f = run(100, consumption=records)
    assert f.demand.window_7.imputed_days == 1
    assert f.demand.adjusted_adc is not None
    assert f.demand.window_7.adc == Decimal(10)  # 6 observed days of 10, imputed 1000 excluded
    assert R.IMPUTED_DAYS_EXCLUDED in [w.code for w in f.warnings]


def test_duplicate_consumption_dates_not_summed_in_forecast() -> None:
    records = [*demand(), ConsumptionRecord(day(-1), 500, ConsumptionDataStatus.OBSERVED)]
    f = run(100, consumption=records)
    assert f.demand.window_7.duplicate_days == 1
    assert f.demand.window_7.adc == Decimal(10)
    assert R.DUPLICATE_OBSERVATIONS_EXCLUDED in [w.code for w in f.warnings]


def test_confirmed_inbound_counts_only_from_its_expected_date() -> None:
    # 100 units, 10/day: stockout day 10. Arrival ON day 10 is available from the start of day 10
    # (C6) and prevents it; arrival on day 11 is too late; stockout stays day 10.
    on_day = run(100, inbound=[shipment("s1", ShipmentStatus.CONFIRMED, day(10), qty=1000)])
    assert on_day.days_until_stockout is None
    late = run(100, inbound=[shipment("s1", ShipmentStatus.CONFIRMED, day(11), qty=1000)])
    assert late.days_until_stockout == 10
    assert late.risk_level is StockoutRiskLevel.HIGH


def test_inbound_on_as_of_is_counted_not_overdue() -> None:
    f = run(0, inbound=[shipment("s1", ShipmentStatus.CONFIRMED, D, qty=1000)])
    assert f.inbound[0].classification is InboundClassification.CONFIRMED
    assert f.inbound[0].counted
    assert f.days_until_stockout is None


def test_expired_recalled_quarantined_batches_are_not_usable_stock() -> None:
    batches = [
        BatchState("e", "N-e", D, 500, 0, BatchStatus.AVAILABLE),  # expires today (B1)
        BatchState("r", "N-r", FAR, 500, 0, BatchStatus.RECALLED),
        BatchState("q", "N-q", FAR, 500, 0, BatchStatus.QUARANTINED),
        BatchState("d", "N-d", FAR, 500, 0, BatchStatus.DAMAGED),
        BatchState("b", "N-b", FAR, 500, 0, BatchStatus.BLOCKED),
    ]
    f = forecast_stockout(
        as_of=D,
        batches=batches,
        consumption=demand(),
        inbound=[],
        supplier_options=supplier(),
        policy=Policy(),
    )
    assert f.quantities.usable_available_quantity == 0
    assert f.quantities.expired_quantity == 500
    assert f.quantities.blocked_quantity == 2000
    assert f.risk_level is StockoutRiskLevel.CRITICAL
    assert f.days_until_stockout == 0


def test_batch_expiring_tomorrow_is_usable_today_only() -> None:
    batches = [BatchState("a", "N-a", day(1), 100, 0, BatchStatus.AVAILABLE)]
    f = forecast_stockout(
        as_of=D,
        batches=batches,
        consumption=demand(),
        inbound=[],
        supplier_options=supplier(),
        policy=Policy(),
    )
    assert f.days_until_stockout == 1  # day 0 consumes 10; the batch expires at start of day 1


def test_rounded_adc_exact_cover_boundary_not_a_day_early() -> None:
    # Regression (WA-R1): adc = 20/30 (rounded at 28 digits); 2 units last exactly 3 days, so the
    # first unmet day is day 3, not day 2.
    records = [
        ConsumptionRecord(day(-o), 1 if o <= 20 else 0, ConsumptionDataStatus.OBSERVED)
        for o in range(1, 31)
    ]
    f = forecast_stockout(
        as_of=D,
        batches=stock(2),
        consumption=records,
        inbound=[],
        supplier_options=supplier(),
        policy=Policy(adc_weight_30=Decimal(1), adc_weight_7=Decimal(0)),
    )
    assert f.days_until_stockout == 3


def test_no_probability_or_confidence_fields_on_forecast() -> None:
    names = {f.name for f in dataclasses.fields(StockoutForecast)}
    assert not {n for n in names if "confidence" in n or "probab" in n}
    assert f"{StockoutForecast.__doc__}".lower().count("probab") == 0


def test_algorithm_modules_never_read_the_clock() -> None:
    for mod in (demand_mod, expiry_mod, forecasting_mod, inventory_mod, projection_mod):
        source = Path(str(mod.__file__)).read_text(encoding="utf-8")
        for forbidden in ("today(", ".now(", "utcnow", "import time", "import random", "uuid"):
            assert forbidden not in source, f"{mod.__name__} uses {forbidden}"


_R = ReasonCode


@pytest.mark.parametrize(
    ("days_until", "usable", "expected_risk", "expected_codes"),
    [
        # critical window (7) and before replenishment (lead 10)
        (
            3,
            50,
            StockoutRiskLevel.CRITICAL,
            (_R.STOCKOUT_WITHIN_CRITICAL_WINDOW, _R.STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE),
        ),
        (
            7,
            50,
            StockoutRiskLevel.CRITICAL,
            (_R.STOCKOUT_WITHIN_CRITICAL_WINDOW, _R.STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE),
        ),
        (9, 50, StockoutRiskLevel.CRITICAL, (_R.STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE,)),
        # lead time + buffer = 10 + 5
        (10, 50, StockoutRiskLevel.HIGH, (_R.STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER,)),
        (15, 50, StockoutRiskLevel.HIGH, (_R.STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER,)),
        (16, 50, StockoutRiskLevel.MEDIUM, (_R.STOCKOUT_WITHIN_HORIZON,)),
        (16, 10, StockoutRiskLevel.MEDIUM, (_R.STOCKOUT_WITHIN_HORIZON, _R.BELOW_REORDER_POINT)),
        (None, 10, StockoutRiskLevel.MEDIUM, (_R.BELOW_REORDER_POINT,)),
        (None, 20, StockoutRiskLevel.LOW, (_R.NO_STOCKOUT_WITHIN_HORIZON,)),
    ],
)
def test_classify_stockout_risk_applies_rules_in_order(
    days_until: int | None,
    usable: int,
    expected_risk: StockoutRiskLevel,
    expected_codes: tuple[ReasonCode, ...],
) -> None:
    risk, codes = forecasting_mod.classify_stockout_risk(
        days_until=days_until,
        usable_available=usable,
        reorder_point=20,
        lead_time_days=10,
        buffer_days=5,
        critical_window_days=7,
    )
    assert (risk, codes) == (expected_risk, expected_codes)


def test_critical_window_alone_when_replenishment_is_faster() -> None:
    risk, codes = forecasting_mod.classify_stockout_risk(
        days_until=5,
        usable_available=50,
        reorder_point=20,
        lead_time_days=3,
        buffer_days=5,
        critical_window_days=7,
    )
    assert (risk, codes) == (
        StockoutRiskLevel.CRITICAL,
        (ReasonCode.STOCKOUT_WITHIN_CRITICAL_WINDOW,),
    )
