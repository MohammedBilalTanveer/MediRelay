"""Pure scenario engine (DOMAIN_RULES 16): events, validation, evaluation, hash stability."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.algorithms import scenario as sc
from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    FacilityStatus,
    InboundSourceType,
    RouteStatus,
    ShipmentStatus,
    StockoutRiskLevel,
    StorageRequirement,
)
from app.algorithms.redistribution import FacilityInfo, MedicineInfo, PairData, RouteInfo
from app.algorithms.types import (
    BatchState,
    ConsumptionRecord,
    InboundEvent,
    Policy,
    SupplierOption,
)

D = date(2026, 12, 7)
POLICY = Policy()


def consumption(per_day: int) -> tuple[ConsumptionRecord, ...]:
    return tuple(
        ConsumptionRecord(D - timedelta(days=i), per_day, ConsumptionDataStatus.OBSERVED)
        for i in range(1, 91)
    )


def batch(bid: str, qty: int, days: int = 400) -> BatchState:
    return BatchState(bid, bid.upper(), D + timedelta(days=days), qty, 0, BatchStatus.AVAILABLE)


SUPPLIER = SupplierOption("sup", "S1", True, 5, D - timedelta(days=300))
SHIPMENT = InboundEvent(
    InboundSourceType.SUPPLIER_SHIPMENT,
    "ship1",
    "SHP-1",
    60,
    D + timedelta(days=2),
    shipment_status=ShipmentStatus.CONFIRMED,
)


def snapshot() -> sc.NetworkSnapshot:
    fac = tuple(FacilityInfo(f, f.upper(), FacilityStatus.ACTIVE, False) for f in ("a", "b"))
    route_ab = sc.SnapshotRoute("b", "a", RouteInfo("r1", 1, False, RouteStatus.AVAILABLE))
    return sc.NetworkSnapshot(
        D,
        fac,
        (MedicineInfo("m", StorageRequirement.ROOM_TEMPERATURE),),
        (route_ab,),
        (
            sc.SnapshotPair(  # recipient a: 100 on hand at 20/day, inbound 60 in 2 days
                "a",
                "m",
                PairData((batch("ba", 100),), consumption(20), (SHIPMENT,), (SUPPLIER,)),
            ),
            sc.SnapshotPair(  # donor b: large surplus
                "b", "m", PairData((batch("bb", 5000),), consumption(10), (), (SUPPLIER,))
            ),
        ),
    )


def pair(s: sc.NetworkSnapshot, f: str) -> PairData:
    return next(p.data for p in s.pairs if p.facility_id == f)


def outcome(e: sc.Evaluation, f: str) -> sc.PairOutcome:
    return next(o for o in e.outcomes if o.facility_id == f)


def apply(*events: sc.ScenarioEvent) -> sc.NetworkSnapshot:
    return sc.apply_events(snapshot(), events)


def test_demand_surge_multiplies_consumption_rounding_up_and_keeps_input_immutable() -> None:
    base = snapshot()
    out = sc.apply_events(base, [sc.DemandSurge("a", "m", Decimal("1.5"))])
    assert {r.quantity for r in pair(out, "a").consumption} == {30}
    assert {r.quantity for r in pair(base, "a").consumption} == {20}
    assert pair(out, "b") == pair(base, "b")
    odd = sc.apply_events(base, [sc.DemandSurge("b", "m", Decimal("1.1"))])
    assert {r.quantity for r in pair(odd, "b").consumption} == {11}
    assert sc.snapshot_document(base) == sc.snapshot_document(snapshot())


def test_surge_never_improves_risk_or_cover() -> None:
    base = sc.evaluate_snapshot(snapshot(), POLICY, 30)
    surged = sc.evaluate_snapshot(apply(sc.DemandSurge("a", "m", Decimal("3"))), POLICY, 30)
    b, s = outcome(base, "a"), outcome(surged, "a")
    rank = {StockoutRiskLevel.CRITICAL: 0, StockoutRiskLevel.HIGH: 1, StockoutRiskLevel.MEDIUM: 2}
    assert rank.get(s.risk_level, 9) <= rank.get(b.risk_level, 9)
    assert s.unmet_units >= b.unmet_units
    assert s.days_of_cover is not None and b.days_of_cover is not None
    assert s.days_of_cover < b.days_of_cover


def test_supplier_delay_shifts_only_the_named_inbound() -> None:
    out = apply(sc.SupplierDelay("ship1", 10))
    (event,) = pair(out, "a").inbound
    assert event.expected_arrival_date == D + timedelta(days=12)
    assert event.quantity == 60
    base = sc.evaluate_snapshot(snapshot(), POLICY, 30)
    delayed = sc.evaluate_snapshot(out, POLICY, 30)
    assert outcome(delayed, "a").unmet_units >= outcome(base, "a").unmet_units


def test_batch_recall_marks_only_that_batch_recalled() -> None:
    out = apply(sc.BatchRecall("ba"))
    assert pair(out, "a").batches[0].status is BatchStatus.RECALLED
    assert pair(out, "b").batches[0].status is BatchStatus.AVAILABLE
    scenario = outcome(sc.evaluate_snapshot(out, POLICY, 30), "a")
    assert scenario.days_of_cover == 0


def test_facility_outage_closes_facility_routes_and_removes_donor() -> None:
    base = sc.evaluate_snapshot(snapshot(), POLICY, 30)
    assert outcome(base, "a").risk_level in sc.ACTION_RISKS
    assert outcome(base, "a").action.donor_id == "b"
    out = apply(sc.FacilityOutage("b"))
    closed = next(f for f in out.facilities if f.facility_id == "b")
    assert closed.status is FacilityStatus.TEMPORARILY_CLOSED
    assert all(r.route.status is RouteStatus.UNAVAILABLE for r in out.routes)
    scenario = sc.evaluate_snapshot(out, POLICY, 30)
    assert outcome(scenario, "a").action.donor_id != "b"
    assert sc.is_changed(outcome(base, "a"), outcome(scenario, "a"))


def test_route_disruption_unavailable_and_delay() -> None:
    off = apply(sc.RouteDisruption("r1", "unavailable"))
    assert off.routes[0].route.status is RouteStatus.UNAVAILABLE
    slow = apply(sc.RouteDisruption("r1", "delay", 4))
    assert slow.routes[0].route.transit_days == 5
    assert slow.routes[0].route.status is RouteStatus.AVAILABLE
    scenario = sc.evaluate_snapshot(off, POLICY, 30)
    assert outcome(scenario, "a").action.donor_id is None


def test_validation_rules() -> None:
    surge = sc.DemandSurge("a", "m", Decimal("2"))
    sc.validate_events([surge], 5)
    with pytest.raises(sc.ScenarioValidationError):
        sc.validate_events([], 5)
    with pytest.raises(sc.ScenarioValidationError):
        sc.validate_events([sc.BatchRecall(str(i)) for i in range(6)], 5)
    with pytest.raises(sc.ScenarioValidationError):
        sc.validate_events([sc.DemandSurge("a", "m", Decimal("1.0"))], 5)
    with pytest.raises(sc.ScenarioValidationError):
        sc.validate_events([sc.SupplierDelay("s", 91)], 5)
    with pytest.raises(sc.ScenarioValidationError):
        sc.validate_events([sc.RouteDisruption("r", "delay")], 5)
    with pytest.raises(sc.ScenarioValidationError):
        sc.validate_events([sc.RouteDisruption("r", "unavailable", 3)], 5)
    with pytest.raises(sc.ScenarioValidationError):
        sc.validate_events([surge, surge], 5)
    with pytest.raises(sc.ScenarioValidationError):
        sc.validate_horizon(6)


def test_reference_checks() -> None:
    base = snapshot()
    sc.check_references(base, [sc.SupplierDelay("ship1", 3), sc.BatchRecall("bb")])
    for bad in (
        sc.SupplierDelay("gone", 3),
        sc.BatchRecall("gone"),
        sc.FacilityOutage("gone"),
        sc.RouteDisruption("gone", "unavailable"),
        sc.DemandSurge("a", "other", Decimal("2")),
    ):
        with pytest.raises(sc.ScenarioValidationError):
            sc.check_references(base, [bad])


def test_hash_is_stable_and_sensitive() -> None:
    h1 = sc.sha256_hex(sc.snapshot_document(snapshot()))
    assert h1 == sc.sha256_hex(sc.snapshot_document(snapshot()))
    assert len(h1) == 64
    assert h1 != sc.sha256_hex(sc.snapshot_document(apply(sc.BatchRecall("ba"))))
    first = sc.evaluate_snapshot(apply(sc.FacilityOutage("b")), POLICY, 30)
    second = sc.evaluate_snapshot(apply(sc.FacilityOutage("b")), POLICY, 30)
    assert first == second


def test_evaluation_calls_forecast_once_per_pair(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0
    original = sc.forecast_stockout

    def counted_forecast(*args: object, **kwargs: object) -> object:
        nonlocal calls
        calls += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(sc, "forecast_stockout", counted_forecast)
    sc.evaluate_snapshot(snapshot(), POLICY, 30)
    assert calls == len(snapshot().pairs)
