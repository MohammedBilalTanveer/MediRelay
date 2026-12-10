"""Pure immutable scenario event transformations."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from decimal import ROUND_CEILING, Decimal

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    FacilityStatus,
    RouteStatus,
)
from app.algorithms.redistribution import FacilityInfo, PairData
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


PairKey = tuple[str, str]


@dataclass(slots=True)
class _Network:
    """Mutable working copy of a snapshot while events are applied, with lookup indexes."""

    facilities: dict[str, FacilityInfo]
    routes: list[SnapshotRoute]
    pairs: dict[PairKey, PairData]
    inbound_pairs: dict[str, set[PairKey]] = field(default_factory=dict)
    batch_pairs: dict[str, set[PairKey]] = field(default_factory=dict)
    route_indexes: dict[str, int] = field(default_factory=dict)
    route_indexes_by_facility: dict[str, set[int]] = field(default_factory=dict)

    @classmethod
    def of(cls, snapshot: NetworkSnapshot) -> _Network:
        network = cls(
            facilities={facility.facility_id: facility for facility in snapshot.facilities},
            routes=list(snapshot.routes),
            pairs={(pair.facility_id, pair.medicine_id): pair.data for pair in snapshot.pairs},
        )
        for pair_key, data in network.pairs.items():
            for inbound in data.inbound:
                network.inbound_pairs.setdefault(inbound.source_id, set()).add(pair_key)
            for batch in data.batches:
                network.batch_pairs.setdefault(batch.batch_id, set()).add(pair_key)
        for index, snapshot_route in enumerate(snapshot.routes):
            network.route_indexes[snapshot_route.route.route_id] = index
            by_facility = network.route_indexes_by_facility
            by_facility.setdefault(snapshot_route.from_facility_id, set()).add(index)
            by_facility.setdefault(snapshot_route.to_facility_id, set()).add(index)
        return network

    def surge(self, event: DemandSurge) -> None:
        key = (event.facility_id, event.medicine_id)
        data = self.pairs[key]
        self.pairs[key] = replace(data, consumption=_surge(data.consumption, event.multiplier))

    def delay(self, event: SupplierDelay) -> None:
        for key in self.inbound_pairs.get(event.shipment_id, ()):
            data = self.pairs[key]
            self.pairs[key] = replace(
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

    def close(self, event: FacilityOutage) -> None:
        self.facilities[event.facility_id] = replace(
            self.facilities[event.facility_id],
            status=FacilityStatus.TEMPORARILY_CLOSED,
        )
        for route_index in self.route_indexes_by_facility.get(event.facility_id, ()):
            snapshot_route = self.routes[route_index]
            self.routes[route_index] = replace(
                snapshot_route,
                route=replace(snapshot_route.route, status=RouteStatus.UNAVAILABLE),
            )

    def recall(self, event: BatchRecall) -> None:
        for key in self.batch_pairs.get(event.batch_id, ()):
            data = self.pairs[key]
            self.pairs[key] = replace(
                data,
                batches=tuple(
                    replace(batch, status=BatchStatus.RECALLED)
                    if batch.batch_id == event.batch_id
                    else batch
                    for batch in data.batches
                ),
            )

    def disrupt(self, event: RouteDisruption) -> None:
        route_index = self.route_indexes[event.route_id]
        self.routes[route_index] = _disrupt(self.routes[route_index], event)

    def apply(self, event: ScenarioEvent) -> None:
        if isinstance(event, DemandSurge):
            self.surge(event)
        elif isinstance(event, SupplierDelay):
            self.delay(event)
        elif isinstance(event, FacilityOutage):
            self.close(event)
        elif isinstance(event, BatchRecall):
            self.recall(event)
        else:
            self.disrupt(event)


def apply_events(
    snapshot: NetworkSnapshot,
    events: Sequence[ScenarioEvent],
) -> NetworkSnapshot:
    network = _Network.of(snapshot)
    for event in events:
        network.apply(event)
    return NetworkSnapshot(
        as_of=snapshot.as_of,
        facilities=tuple(
            network.facilities[facility.facility_id] for facility in snapshot.facilities
        ),
        medicines=snapshot.medicines,
        routes=tuple(network.routes),
        pairs=tuple(
            SnapshotPair(
                pair.facility_id,
                pair.medicine_id,
                network.pairs[(pair.facility_id, pair.medicine_id)],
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
