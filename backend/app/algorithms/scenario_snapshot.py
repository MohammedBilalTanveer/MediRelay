"""Immutable scenario snapshot types and reference validation."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from app.algorithms.redistribution import FacilityInfo, MedicineInfo, PairData, RouteInfo
from app.algorithms.scenario_events import (
    BatchRecall,
    DemandSurge,
    FacilityOutage,
    RouteDisruption,
    ScenarioEvent,
    ScenarioValidationError,
    SupplierDelay,
)


@dataclass(frozen=True, slots=True)
class SnapshotRoute:
    from_facility_id: str
    to_facility_id: str
    route: RouteInfo


@dataclass(frozen=True, slots=True)
class SnapshotPair:
    facility_id: str
    medicine_id: str
    data: PairData


@dataclass(frozen=True, slots=True)
class NetworkSnapshot:
    as_of: date
    facilities: tuple[FacilityInfo, ...]
    medicines: tuple[MedicineInfo, ...]
    routes: tuple[SnapshotRoute, ...]
    pairs: tuple[SnapshotPair, ...]


def check_references(snapshot: NetworkSnapshot, events: Sequence[ScenarioEvent]) -> None:
    facilities = {facility.facility_id for facility in snapshot.facilities}
    medicines = {medicine.medicine_id for medicine in snapshot.medicines}
    route_ids = {snapshot_route.route.route_id for snapshot_route in snapshot.routes}
    batch_ids = {batch.batch_id for pair in snapshot.pairs for batch in pair.data.batches}
    shipment_ids = {inbound.source_id for pair in snapshot.pairs for inbound in pair.data.inbound}
    pairs = {(pair.facility_id, pair.medicine_id) for pair in snapshot.pairs}
    for event in events:
        if isinstance(event, DemandSurge):
            if event.facility_id not in facilities or event.medicine_id not in medicines:
                raise ScenarioValidationError(
                    "demand_surge references an unknown facility/medicine"
                )
            if (event.facility_id, event.medicine_id) not in pairs:
                raise ScenarioValidationError(
                    "demand_surge needs a pair with batches or consumption"
                )
        elif isinstance(event, SupplierDelay) and event.shipment_id not in shipment_ids:
            raise ScenarioValidationError("supplier_delay needs an open (not yet received) inbound")
        elif isinstance(event, FacilityOutage) and event.facility_id not in facilities:
            raise ScenarioValidationError("facility_outage references an unknown facility")
        elif isinstance(event, BatchRecall) and event.batch_id not in batch_ids:
            raise ScenarioValidationError("batch_recall references an unknown batch")
        elif isinstance(event, RouteDisruption) and event.route_id not in route_ids:
            raise ScenarioValidationError("route_disruption references an unknown route")
