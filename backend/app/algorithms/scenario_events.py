"""Scenario event contracts, limits and validation."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.algorithms.enums import ScenarioEventType

MIN_EVENTS = 1
MIN_HORIZON_DAYS = 7
MAX_HORIZON_DAYS = 90
SURGE_MIN = Decimal("1.1")
SURGE_MAX = Decimal("5.0")
DELAY_MIN, DELAY_MAX = 1, 90
EXTRA_DAYS_MIN, EXTRA_DAYS_MAX = 1, 30
ROUTE_MODES = ("unavailable", "delay")


class ScenarioValidationError(ValueError):
    """An event or snapshot reference violates SC2 (mapped to 422 by the service)."""


@dataclass(frozen=True, slots=True)
class DemandSurge:
    facility_id: str
    medicine_id: str
    multiplier: Decimal
    type: ScenarioEventType = ScenarioEventType.DEMAND_SURGE


@dataclass(frozen=True, slots=True)
class SupplierDelay:
    shipment_id: str
    delay_days: int
    type: ScenarioEventType = ScenarioEventType.SUPPLIER_DELAY


@dataclass(frozen=True, slots=True)
class FacilityOutage:
    facility_id: str
    type: ScenarioEventType = ScenarioEventType.FACILITY_OUTAGE


@dataclass(frozen=True, slots=True)
class BatchRecall:
    batch_id: str
    type: ScenarioEventType = ScenarioEventType.BATCH_RECALL


@dataclass(frozen=True, slots=True)
class RouteDisruption:
    route_id: str
    mode: str
    extra_days: int | None = None
    type: ScenarioEventType = ScenarioEventType.ROUTE_DISRUPTION


ScenarioEvent = DemandSurge | SupplierDelay | FacilityOutage | BatchRecall | RouteDisruption


def _event_key(event: ScenarioEvent) -> tuple[str, ...]:
    match event:
        case DemandSurge():
            return (event.type.value, event.facility_id, event.medicine_id)
        case SupplierDelay():
            return (event.type.value, event.shipment_id)
        case FacilityOutage():
            return (event.type.value, event.facility_id)
        case BatchRecall():
            return (event.type.value, event.batch_id)
        case RouteDisruption():
            return (event.type.value, event.route_id)


def validate_events(events: Sequence[ScenarioEvent], max_events: int) -> None:
    if not MIN_EVENTS <= len(events) <= max_events:
        raise ScenarioValidationError(f"a scenario needs {MIN_EVENTS}-{max_events} events")
    keys = [_event_key(event) for event in events]
    if len(set(keys)) != len(keys):
        raise ScenarioValidationError("two events target the same entity with the same type")
    for event in events:
        _validate_event(event)


def _validate_event(event: ScenarioEvent) -> None:
    if isinstance(event, DemandSurge) and not SURGE_MIN <= event.multiplier <= SURGE_MAX:
        raise ScenarioValidationError("multiplier must be within 1.1-5.0")
    if isinstance(event, SupplierDelay) and not DELAY_MIN <= event.delay_days <= DELAY_MAX:
        raise ScenarioValidationError("delay_days must be within 1-90")
    if isinstance(event, RouteDisruption):
        _validate_route_disruption(event)


def _validate_route_disruption(event: RouteDisruption) -> None:
    if event.mode not in ROUTE_MODES:
        raise ScenarioValidationError("route mode must be 'unavailable' or 'delay'")
    if event.mode == "delay":
        if event.extra_days is None or not EXTRA_DAYS_MIN <= event.extra_days <= EXTRA_DAYS_MAX:
            raise ScenarioValidationError("extra_days must be within 1-30 for mode delay")
    elif event.extra_days is not None:
        raise ScenarioValidationError("extra_days applies only to mode delay")


def validate_horizon(horizon_days: int) -> None:
    if not MIN_HORIZON_DAYS <= horizon_days <= MAX_HORIZON_DAYS:
        raise ScenarioValidationError(
            f"horizon_days must be within {MIN_HORIZON_DAYS}-{MAX_HORIZON_DAYS}"
        )
