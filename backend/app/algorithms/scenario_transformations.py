"""Pure immutable scenario event transformations."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from decimal import ROUND_CEILING, Decimal

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    FacilityStatus,
    RouteStatus,
)
from app.algorithms.scenario_events import (
    BatchRecall,
    DemandSurge,
    FacilityOutage,
    RouteDisruption,
    ScenarioEvent,
    SupplierDelay,
)
from app.algorithms.scenario_snapshot import (
    NetworkSnapshot,
    SnapshotPair,
    SnapshotRoute,
)
from app.algorithms.types import ConsumptionRecord


def _surge(
    records: Sequence[ConsumptionRecord],
    multiplier: Decimal,
) -> tuple[ConsumptionRecord, ...]:
    output: list[ConsumptionRecord] = []
    for record in records:
        if record.data_status is ConsumptionDataStatus.MISSING or record.quantity is None:
            output.append(record)
        else:
            quantity = int(
                (Decimal(record.quantity) * multiplier).to_integral_value(rounding=ROUND_CEILING)
            )
            output.append(replace(record, quantity=quantity))
    return tuple(output)


def apply_events(
    snapshot: NetworkSnapshot,
    events: Sequence[ScenarioEvent],
) -> NetworkSnapshot:
    facilities = {facility.facility_id: facility for facility in snapshot.facilities}
    routes = list(snapshot.routes)
    pairs = {(pair.facility_id, pair.medicine_id): pair.data for pair in snapshot.pairs}
    inbound_pairs: dict[str, set[tuple[str, str]]] = {}
    batch_pairs: dict[str, set[tuple[str, str]]] = {}
    for pair_key, data in pairs.items():
        for inbound in data.inbound:
            inbound_pairs.setdefault(inbound.source_id, set()).add(pair_key)
        for batch in data.batches:
            batch_pairs.setdefault(batch.batch_id, set()).add(pair_key)
    route_indexes = {
        snapshot_route.route.route_id: index for index, snapshot_route in enumerate(snapshot.routes)
    }
    route_indexes_by_facility: dict[str, set[int]] = {}
    for index, snapshot_route in enumerate(snapshot.routes):
        route_indexes_by_facility.setdefault(snapshot_route.from_facility_id, set()).add(index)
        route_indexes_by_facility.setdefault(snapshot_route.to_facility_id, set()).add(index)

    for event in events:
        if isinstance(event, DemandSurge):
            key = (event.facility_id, event.medicine_id)
            data = pairs[key]
            pairs[key] = replace(data, consumption=_surge(data.consumption, event.multiplier))
        elif isinstance(event, SupplierDelay):
            for key in inbound_pairs.get(event.shipment_id, ()):
                data = pairs[key]
                pairs[key] = replace(
                    data,
                    inbound=tuple(
                        replace(
                            inbound,
                            expected_arrival_date=inbound.expected_arrival_date.fromordinal(
                                inbound.expected_arrival_date.toordinal() + event.delay_days
                            ),
                        )
                        if inbound.source_id == event.shipment_id
                        else inbound
                        for inbound in data.inbound
                    ),
                )
        elif isinstance(event, FacilityOutage):
            facilities[event.facility_id] = replace(
                facilities[event.facility_id],
                status=FacilityStatus.TEMPORARILY_CLOSED,
            )
            for route_index in route_indexes_by_facility.get(event.facility_id, ()):
                snapshot_route = routes[route_index]
                routes[route_index] = replace(
                    snapshot_route,
                    route=replace(snapshot_route.route, status=RouteStatus.UNAVAILABLE),
                )
        elif isinstance(event, BatchRecall):
            for key in batch_pairs.get(event.batch_id, ()):
                data = pairs[key]
                pairs[key] = replace(
                    data,
                    batches=tuple(
                        replace(batch, status=BatchStatus.RECALLED)
                        if batch.batch_id == event.batch_id
                        else batch
                        for batch in data.batches
                    ),
                )
        else:
            route_index = route_indexes[event.route_id]
            routes[route_index] = _disrupt(routes[route_index], event)

    return NetworkSnapshot(
        as_of=snapshot.as_of,
        facilities=tuple(facilities[facility.facility_id] for facility in snapshot.facilities),
        medicines=snapshot.medicines,
        routes=tuple(routes),
        pairs=tuple(
            SnapshotPair(
                pair.facility_id, pair.medicine_id, pairs[(pair.facility_id, pair.medicine_id)]
            )
            for pair in snapshot.pairs
        ),
    )


def _disrupt(route: SnapshotRoute, event: RouteDisruption) -> SnapshotRoute:
    if event.mode == "unavailable":
        return replace(
            route,
            route=replace(route.route, status=RouteStatus.UNAVAILABLE),
        )
    return replace(
        route,
        route=replace(
            route.route,
            transit_days=route.route.transit_days + (event.extra_days or 0),
        ),
    )
