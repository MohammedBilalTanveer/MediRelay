"""L1 supplier selection, risk ordering and forecast edge cases (setup in `forecasting_support`)."""

from __future__ import annotations

import dataclasses
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

import app.algorithms.demand as demand_mod
import app.algorithms.expiry as expiry_mod
import app.algorithms.forecasting as forecasting_mod
import app.algorithms.inventory as inventory_mod
import app.algorithms.projection as projection_mod
from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    InboundClassification,
    ReasonCode,
    ShipmentStatus,
    StockoutRiskLevel,
)
from app.algorithms.forecasting import forecast_stockout, risk_sort_key, select_supplier_option
from app.algorithms.types import (
    BatchState,
    ConsumptionRecord,
    Policy,
    StockoutForecast,
    SupplierOption,
)
from tests.unit.forecasting_support import FAR, D, R, day, demand, run, shipment, stock, supplier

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
