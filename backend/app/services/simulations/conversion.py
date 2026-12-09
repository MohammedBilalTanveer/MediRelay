"""Pydantic/algorithm event conversion and snapshot reference checks."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.algorithms import scenario as sc
from app.core.errors import NotFoundError
from app.models import (
    Facility,
    IncomingShipment,
    InventoryBatch,
    Medicine,
    TransportRoute,
)
from app.schemas import simulations as sch


def to_engine(event: sch.ScenarioEventIn) -> sc.ScenarioEvent:
    if isinstance(event, sch.DemandSurgeEvent):
        return sc.DemandSurge(
            str(event.facility_id),
            str(event.medicine_id),
            Decimal(str(event.multiplier)),
        )
    if isinstance(event, sch.SupplierDelayEvent):
        return sc.SupplierDelay(str(event.shipment_id), event.delay_days)
    if isinstance(event, sch.FacilityOutageEvent):
        return sc.FacilityOutage(str(event.facility_id))
    if isinstance(event, sch.BatchRecallEvent):
        return sc.BatchRecall(str(event.batch_id))
    return sc.RouteDisruption(
        str(event.route_id),
        event.mode,
        event.extra_days,
    )


def require_exist(
    session: Session,
    events: list[sch.ScenarioEventIn],
) -> None:
    checks: list[tuple[type[Any], uuid.UUID, str]] = []
    for event in events:
        if isinstance(event, sch.DemandSurgeEvent):
            checks += [
                (Facility, event.facility_id, "Facility"),
                (Medicine, event.medicine_id, "Medicine"),
            ]
        elif isinstance(event, sch.SupplierDelayEvent):
            checks.append((IncomingShipment, event.shipment_id, "Shipment"))
        elif isinstance(event, sch.FacilityOutageEvent):
            checks.append((Facility, event.facility_id, "Facility"))
        elif isinstance(event, sch.BatchRecallEvent):
            checks.append((InventoryBatch, event.batch_id, "Batch"))
        else:
            checks.append((TransportRoute, event.route_id, "Route"))
    for model, primary_key, label in checks:
        if session.get(model, primary_key) is None:
            raise NotFoundError(
                f"{label} not found.",
                details={"id": str(primary_key)},
            )


def require_scope(
    session: Session,
    events: list[sch.ScenarioEventIn],
    facility_ids: Collection[uuid.UUID] | None,
) -> None:
    if facility_ids is None:
        return
    allowed = set(facility_ids)
    for event in events:
        if isinstance(event, (sch.DemandSurgeEvent, sch.FacilityOutageEvent)):
            if event.facility_id not in allowed:
                raise NotFoundError("Scenario event resource not found.")
        elif isinstance(event, sch.SupplierDelayEvent):
            shipment = session.get(IncomingShipment, event.shipment_id)
            if shipment is None or shipment.facility_id not in allowed:
                raise NotFoundError("Scenario event resource not found.")
        elif isinstance(event, sch.BatchRecallEvent):
            batch = session.get(InventoryBatch, event.batch_id)
            if batch is None or batch.facility_id not in allowed:
                raise NotFoundError("Scenario event resource not found.")
        else:
            route = session.get(TransportRoute, event.route_id)
            if (
                route is None
                or route.from_facility_id not in allowed
                or route.to_facility_id not in allowed
            ):
                raise NotFoundError("Scenario event resource not found.")
