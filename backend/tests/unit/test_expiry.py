"""E1-E6 expiry intelligence (hand-calculated expectations).

Common setup: as_of = 2026-12-07 (D), Policy() defaults (high-risk <= 30 days, window 90),
demand 5/day for 90 observed days so adjusted_adc == 5 exactly. Consumption on day k of the
projection happens after expiry of lots whose expires_on == that day (B1), so a lot expiring at
D+n can be consumed on days D .. D+n-1, i.e. n days.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    ExpiryAssessmentStatus,
    ExpiryRiskLevel,
    InboundSourceType,
    ReasonCode,
    ShipmentStatus,
    TransferStatus,
)
from app.algorithms.expiry import assess_expiry, assess_expiry_from_demand
from app.algorithms.forecasting import forecast_stockout
from app.algorithms.types import (
    BatchExpiryAssessment,
    BatchState,
    ConsumptionRecord,
    ExpiryAssessment,
    InboundEvent,
    Policy,
)

D = date(2026, 12, 7)
R = ReasonCode
S = ExpiryAssessmentStatus


def day(n: int) -> date:
    return D + timedelta(days=n)


def demand(rate: int = 5) -> list[ConsumptionRecord]:
    return [ConsumptionRecord(day(-o), rate, ConsumptionDataStatus.OBSERVED) for o in range(1, 91)]


def batch(
    bid: str,
    units: int,
    exp: int | None,
    *,
    reserved: int = 0,
    status: BatchStatus = BatchStatus.AVAILABLE,
) -> BatchState:
    return BatchState(bid, f"N-{bid}", None if exp is None else day(exp), units, reserved, status)


def run(
    batches: list[BatchState],
    *,
    consumption: list[ConsumptionRecord] | None = None,
    inbound: list[InboundEvent] | None = None,
    window: int | None = None,
) -> ExpiryAssessment:
    return assess_expiry(
        as_of=D,
        batches=batches,
        consumption=demand() if consumption is None else consumption,
        inbound=inbound or [],
        policy=Policy(),
        window_days=window,
    )


def by_id(result: ExpiryAssessment, bid: str) -> BatchExpiryAssessment:
    return next(b for b in result.batches if b.batch_id == bid)


def test_fefo_two_batches_exact_consumed_residual() -> None:
    result = run([batch("B", 100, 60), batch("A", 400, 28)])
    a, b = by_id(result, "A"), by_id(result, "B")
    # A: 28 days x 5 = 140 consumed, 260 residual, 28 <= 30 days -> high.
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (140, 260)
    assert a.assessment_status is S.ASSESSED
    assert a.risk_level is ExpiryRiskLevel.HIGH
    assert a.reason_codes == (R.PROJECTED_RESIDUAL_AT_EXPIRY,)
    assert a.days_to_expiry == 28
    # B starts being consumed at D+28: 32 days x 5 = 160 > 100, so fully consumed.
    assert (b.projected_consumed_before_expiry, b.projected_residual_at_expiry) == (100, 0)
    assert b.risk_level is ExpiryRiskLevel.LOW
    assert b.reason_codes == (R.NO_PROJECTED_RESIDUAL,)
    assert [x.batch_id for x in result.batches] == ["A", "B"]
    assert result.total_projected_residual == 260
    assert result.window_days == 90
    assert result.projection is not None
    assert result.projection.horizon_days == 91


def test_medium_risk_beyond_high_risk_days() -> None:
    # 1000 units expiring D+45: 45 x 5 = 225 consumed, 775 residual, 45 > 30 -> medium.
    a = by_id(run([batch("A", 1000, 45)]), "A")
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (225, 775)
    assert a.risk_level is ExpiryRiskLevel.MEDIUM


def test_expiry_equal_as_of_is_expired_write_off() -> None:
    result = run([batch("A", 50, 0), batch("B", 100, 28)])
    a = by_id(result, "A")
    assert a.assessment_status is S.EXPIRED
    assert a.is_write_off_candidate is True
    assert a.projected_residual_at_expiry == 50
    assert a.projected_consumed_before_expiry == 0
    assert a.risk_level is None
    assert a.reason_codes == (R.BATCH_EXPIRED,)
    assert a.days_to_expiry == 0
    # Expired units absorb no demand: B consumed 28 x 5 = 140 > 100 -> all 100.
    assert by_id(result, "B").projected_consumed_before_expiry == 100
    # Expired residual is not part of the assessed total.
    assert result.total_projected_residual == 0


def test_expiry_on_last_window_day_is_listed_and_captured() -> None:
    result = run([batch("A", 1000, 30), batch("L", 10, 31)], window=30)
    assert [b.batch_id for b in result.batches] == ["A"]
    a = result.batches[0]
    # Horizon 31 days captures expiry at D+30: 30 x 5 = 150 consumed, 850 residual, high.
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (150, 850)
    assert a.risk_level is ExpiryRiskLevel.HIGH
    assert result.total_projected_residual == 850


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (BatchStatus.RECALLED, R.BATCH_RECALLED),
        (BatchStatus.QUARANTINED, R.BATCH_QUARANTINED),
        (BatchStatus.DAMAGED, R.BATCH_DAMAGED),
        (BatchStatus.BLOCKED, R.BATCH_BLOCKED),
    ],
)
def test_blocked_batches_excluded_from_projection(status: BatchStatus, code: R) -> None:
    alone = run([batch("A", 400, 28)])
    with_blocked = run([batch("A", 400, 28), batch("X", 1000, 5, status=status)])
    x = by_id(with_blocked, "X")
    assert x.assessment_status is S.BLOCKED
    assert x.reason_codes == (code,)
    assert x.projected_consumed_before_expiry is None
    assert x.projected_residual_at_expiry is None
    assert x.risk_level is None
    # Blocked units do not absorb demand: A unchanged (140 consumed, 260 residual).
    a = by_id(with_blocked, "A")
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (140, 260)
    assert a == by_id(alone, "A")
    assert with_blocked.total_projected_residual == 260


def test_blocked_batch_listed_regardless_of_expiry() -> None:
    result = run(
        [batch("X", 10, 400, status=BatchStatus.RECALLED)],
        window=7,
    )
    assert [b.batch_id for b in result.batches] == ["X"]


def test_reserved_units_not_exposed() -> None:
    result = run([batch("A", 100, 10, reserved=100)])
    a = result.batches[0]
    assert a.available == 0
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (0, 0)
    assert a.risk_level is ExpiryRiskLevel.LOW


def test_partial_reservation_only_available_is_assessed() -> None:
    # 100 on hand, 60 reserved -> 40 available; 10 days x 5 = 50 >= 40 -> consumed 40, no residual.
    a = run([batch("A", 100, 10, reserved=60)]).batches[0]
    assert (a.on_hand, a.reserved, a.available) == (100, 60, 40)
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (40, 0)


def test_zero_demand_sufficient_history_residual_is_available() -> None:
    zero = demand(0)
    result = run([batch("S", 100, 10), batch("M", 80, 45, reserved=20)], consumption=zero)
    s, m = by_id(result, "S"), by_id(result, "M")
    assert (s.projected_consumed_before_expiry, s.projected_residual_at_expiry) == (0, 100)
    assert s.risk_level is ExpiryRiskLevel.HIGH
    assert (m.projected_consumed_before_expiry, m.projected_residual_at_expiry) == (0, 60)
    assert m.risk_level is ExpiryRiskLevel.MEDIUM
    assert result.total_projected_residual == 160


def test_undefined_demand_is_demand_unknown() -> None:
    result = run([batch("A", 100, 10), batch("E", 5, 0)], consumption=[])
    assert result.projection is None
    assert result.total_projected_residual is None
    a = by_id(result, "A")
    assert a.assessment_status is S.DEMAND_UNKNOWN
    assert a.reason_codes == (R.INSUFFICIENT_DEMAND_HISTORY,)
    assert a.projected_residual_at_expiry is None
    assert a.projected_consumed_before_expiry is None
    assert a.risk_level is None
    # Expired status does not depend on demand.
    assert by_id(result, "E").assessment_status is S.EXPIRED
    assert R.INSUFFICIENT_DEMAND_HISTORY in result.reason_codes


def test_expiry_unknown_batch() -> None:
    result = run([batch("U", 30, None), batch("A", 100, 10)])
    assert [b.batch_id for b in result.batches] == ["A", "U"]  # unknown expiry last
    u = by_id(result, "U")
    assert u.assessment_status is S.EXPIRY_UNKNOWN
    assert u.reason_codes == (R.EXPIRY_DATE_MISSING,)
    assert u.days_to_expiry is None
    assert u.projected_residual_at_expiry is None
    assert u.risk_level is None


def test_near_expiry_but_fully_consumed_is_low() -> None:
    # 20 units expiring in 5 days, demand 5/day -> consumed in 4 days (E6).
    a = run([batch("A", 20, 5)]).batches[0]
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (20, 0)
    assert a.risk_level is ExpiryRiskLevel.LOW


def test_listing_window_and_zero_on_hand() -> None:
    batches = [
        batch("N", 100, 5),
        batch("F", 100, 40),
        batch("Z", 0, 3),
    ]
    assert [b.batch_id for b in run(batches, window=7).batches] == ["N"]
    assert [b.batch_id for b in run(batches, window=30).batches] == ["N"]
    assert [b.batch_id for b in run(batches, window=60).batches] == ["N", "F"]
    assert [b.batch_id for b in run(batches, window=90).batches] == ["N", "F"]
    # Default window comes from the policy (90).
    assert [b.batch_id for b in run(batches).batches] == ["N", "F"]


@pytest.mark.parametrize("window", [0, 1, 14, 45, 91, 365])
def test_invalid_window_raises(window: int) -> None:
    with pytest.raises(ValueError):
        run([batch("A", 10, 5)], window=window)


def test_listing_order_by_expiry_then_batch_number() -> None:
    result = run([batch("c", 10, 20), batch("b", 10, 20), batch("a", 10, 10)])
    assert [b.batch_number for b in result.batches] == ["N-a", "N-b", "N-c"]


def test_counted_inbound_with_earlier_expiry_increases_residual() -> None:
    transfer = InboundEvent(
        source_type=InboundSourceType.TRANSFER,
        source_id="t1",
        reference_code="T1",
        quantity=100,
        expected_arrival_date=day(1),
        transfer_status=TransferStatus.DISPATCHED_SIMULATED,
        expires_on=day(10),
        lot_key="x",
    )
    result = run([batch("A", 400, 28)], inbound=[transfer])
    a = by_id(result, "A")
    # A consumed on D (5) and on D+10..D+27 (18 x 5 = 90) = 95; inbound lot eats D+1..D+9.
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (95, 305)
    assert result.total_projected_residual == 305  # inbound lot is not a listed batch


def test_unknown_expiry_supplier_inbound_does_not_change_residual() -> None:
    shipment = InboundEvent(
        source_type=InboundSourceType.SUPPLIER_SHIPMENT,
        source_id="s1",
        reference_code="S1",
        quantity=500,
        expected_arrival_date=day(1),
        shipment_status=ShipmentStatus.CONFIRMED,
    )
    result = run([batch("A", 400, 28)], inbound=[shipment])
    a = by_id(result, "A")
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (140, 260)


def test_overdue_inbound_not_counted_and_warns_once() -> None:
    overdue = [
        InboundEvent(
            source_type=InboundSourceType.SUPPLIER_SHIPMENT,
            source_id=sid,
            reference_code=sid,
            quantity=500,
            expected_arrival_date=day(-1),
            shipment_status=ShipmentStatus.CONFIRMED,
            expires_on=day(2),
        )
        for sid in ("s1", "s2")
    ]
    result = run([batch("A", 400, 28)], inbound=overdue)
    assert [w.code for w in result.warnings].count(R.INBOUND_OVERDUE) == 1
    assert by_id(result, "A").projected_residual_at_expiry == 260


# --- WA-R1 edge cases -----------------------------------------------------------------------


def test_fefo_tie_on_same_expiry_breaks_by_batch_id() -> None:
    # Both expire D+10: 5/day x 10 days = 50 units consumed in total, A (tie-break) first.
    result = run([batch("B", 40, 10), batch("A", 40, 10)])
    assert by_id(result, "A").projected_consumed_before_expiry == 40
    assert by_id(result, "B").projected_consumed_before_expiry == 10
    assert by_id(result, "B").projected_residual_at_expiry == 30


def test_consumed_and_residual_account_for_every_unit_exactly_once() -> None:
    result = run([batch("A", 30, 5), batch("B", 100, 20), batch("C", 60, 40)], window=60)
    for b in result.batches:
        assert b.projected_consumed_before_expiry is not None
        assert b.projected_residual_at_expiry is not None
        assert b.projected_consumed_before_expiry + b.projected_residual_at_expiry == b.available
    assert by_id(result, "A").projected_consumed_before_expiry == 25  # days 0..4 at 5/day
    assert by_id(result, "A").projected_residual_at_expiry == 5
    assert by_id(result, "B").projected_consumed_before_expiry == 75  # days 5..19 at 5/day
    assert by_id(result, "B").projected_residual_at_expiry == 25
    assert by_id(result, "C").projected_consumed_before_expiry == 60  # days 20..39: 100 > 60
    assert by_id(result, "C").projected_residual_at_expiry == 0


def test_batch_usable_through_day_before_expiry() -> None:
    # Expires D+2: consumable on D and D+1 only -> 10 consumed, 90 residual (not 15 / 85).
    a = by_id(run([batch("A", 100, 2)]), "A")
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (10, 90)


def test_rounded_adc_exact_consumption_is_not_floored_down() -> None:
    # Regression (WA-R1): adc = 20/30 is rounded at 28 digits, so consuming 2 units over 3 days
    # produced 1.9999999999999999999999999999 and floor() reported 1 consumed instead of 2.
    records = [
        ConsumptionRecord(day(-o), 1 if o <= 20 else 0, ConsumptionDataStatus.OBSERVED)
        for o in range(1, 31)
    ]
    result = assess_expiry(
        as_of=D,
        batches=[batch("A", 2, 3)],
        consumption=records,
        inbound=[],
        policy=Policy(adc_weight_30=Decimal(1), adc_weight_7=Decimal(0)),
        window_days=7,
    )
    a = by_id(result, "A")
    assert (a.projected_consumed_before_expiry, a.projected_residual_at_expiry) == (2, 0)
    assert a.risk_level is ExpiryRiskLevel.LOW


def test_expired_batch_is_not_a_projection_lot() -> None:
    result = run([batch("X", 500, -3)])
    assert result.projection is not None
    assert result.projection.lots == ()


def test_demand_based_helper_matches_compatible_wrapper() -> None:
    batches = [batch("A", 100, 28)]
    consumption_rows = demand(5)
    policy = Policy()
    wrapped = assess_expiry(
        as_of=D,
        batches=batches,
        consumption=consumption_rows,
        inbound=[],
        policy=policy,
        window_days=90,
    )
    forecast = forecast_stockout(
        as_of=D,
        batches=batches,
        consumption=consumption_rows,
        inbound=[],
        supplier_options=[],
        policy=policy,
        horizon_days=30,
    )
    reused = assess_expiry_from_demand(
        as_of=D,
        batches=batches,
        inbound=[],
        policy=policy,
        demand=forecast.demand,
        window_days=90,
    )
    assert reused == wrapped
