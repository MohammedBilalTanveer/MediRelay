"""Scenario transformation and evaluation (scenario-1.0.0, DOMAIN_RULES section 16).

Pure: standard library plus the other pure algorithm modules. No DB, IO, clock or randomness.
A `NetworkSnapshot` is immutable; `apply_events` returns a new snapshot and never edits the
input. The same stockout, expiry, procurement and redistribution engines evaluate baseline and
scenario snapshots (SC3), so the simulator contains no business rule of its own.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_CEILING, Decimal
from typing import Any

from app.algorithms.enums import (
    BatchStatus,
    CandidateStatus,
    ConsumptionDataStatus,
    FacilityStatus,
    ProcurementRecommendationStatus,
    RouteStatus,
    ScenarioEventType,
    StockoutRiskLevel,
)
from app.algorithms.expiry import assess_expiry_from_demand
from app.algorithms.forecasting import forecast_stockout
from app.algorithms.procurement import recommend_procurement_from_forecast
from app.algorithms.redistribution import (
    DonorInput,
    FacilityInfo,
    MedicineInfo,
    PairData,
    RouteInfo,
    ceil_units,
    find_redistribution_options,
)
from app.algorithms.types import ConsumptionRecord, DomainWarning, Policy

MIN_EVENTS = 1
MIN_HORIZON_DAYS = 7
MAX_HORIZON_DAYS = 90
SURGE_MIN = Decimal("1.1")
SURGE_MAX = Decimal("5.0")
DELAY_MIN, DELAY_MAX = 1, 90
EXTRA_DAYS_MIN, EXTRA_DAYS_MAX = 1, 30
ROUTE_MODES = ("unavailable", "delay")
ACTION_RISKS = (StockoutRiskLevel.CRITICAL, StockoutRiskLevel.HIGH)


class ScenarioValidationError(ValueError):
    """An event or snapshot reference violates SC2 (mapped to 422 by the service)."""


# ---------------------------------------------------------------------------
# Events (SC2)
# ---------------------------------------------------------------------------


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
    mode: str  # "unavailable" | "delay"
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
    """SC2 ranges. Pydantic enforces the same bounds at the API edge; this guards the engine."""
    if not MIN_EVENTS <= len(events) <= max_events:
        raise ScenarioValidationError(f"a scenario needs {MIN_EVENTS}-{max_events} events")
    keys = [_event_key(e) for e in events]
    if len(set(keys)) != len(keys):
        raise ScenarioValidationError("two events target the same entity with the same type")
    for e in events:
        if isinstance(e, DemandSurge) and not SURGE_MIN <= e.multiplier <= SURGE_MAX:
            raise ScenarioValidationError("multiplier must be within 1.1-5.0")
        if isinstance(e, SupplierDelay) and not DELAY_MIN <= e.delay_days <= DELAY_MAX:
            raise ScenarioValidationError("delay_days must be within 1-90")
        if isinstance(e, RouteDisruption):
            if e.mode not in ROUTE_MODES:
                raise ScenarioValidationError("route mode must be 'unavailable' or 'delay'")
            if e.mode == "delay":
                if e.extra_days is None or not EXTRA_DAYS_MIN <= e.extra_days <= EXTRA_DAYS_MAX:
                    raise ScenarioValidationError("extra_days must be within 1-30 for mode delay")
            elif e.extra_days is not None:
                raise ScenarioValidationError("extra_days applies only to mode delay")


def validate_horizon(horizon_days: int) -> None:
    if not MIN_HORIZON_DAYS <= horizon_days <= MAX_HORIZON_DAYS:
        raise ScenarioValidationError(
            f"horizon_days must be within {MIN_HORIZON_DAYS}-{MAX_HORIZON_DAYS}"
        )


# ---------------------------------------------------------------------------
# Snapshot (SC1)
# ---------------------------------------------------------------------------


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
    """Every event must be applicable to the snapshot; otherwise `ScenarioValidationError`."""
    facilities = {f.facility_id for f in snapshot.facilities}
    medicines = {m.medicine_id for m in snapshot.medicines}
    route_ids = {r.route.route_id for r in snapshot.routes}
    batch_ids = {b.batch_id for p in snapshot.pairs for b in p.data.batches}
    shipment_ids = {e.source_id for p in snapshot.pairs for e in p.data.inbound}
    pairs = {(p.facility_id, p.medicine_id) for p in snapshot.pairs}
    for e in events:
        if isinstance(e, DemandSurge):
            if e.facility_id not in facilities or e.medicine_id not in medicines:
                raise ScenarioValidationError(
                    "demand_surge references an unknown facility/medicine"
                )
            if (e.facility_id, e.medicine_id) not in pairs:
                raise ScenarioValidationError(
                    "demand_surge needs a pair with batches or consumption"
                )
        elif isinstance(e, SupplierDelay) and e.shipment_id not in shipment_ids:
            raise ScenarioValidationError("supplier_delay needs an open (not yet received) inbound")
        elif isinstance(e, FacilityOutage) and e.facility_id not in facilities:
            raise ScenarioValidationError("facility_outage references an unknown facility")
        elif isinstance(e, BatchRecall) and e.batch_id not in batch_ids:
            raise ScenarioValidationError("batch_recall references an unknown batch")
        elif isinstance(e, RouteDisruption) and e.route_id not in route_ids:
            raise ScenarioValidationError("route_disruption references an unknown route")


def _surge(
    records: Sequence[ConsumptionRecord], multiplier: Decimal
) -> tuple[ConsumptionRecord, ...]:
    """F8 surge: observed/imputed daily quantities x multiplier, rounded up (monotone)."""
    out: list[ConsumptionRecord] = []
    for r in records:
        if r.data_status is ConsumptionDataStatus.MISSING or r.quantity is None:
            out.append(r)
        else:
            q = int((Decimal(r.quantity) * multiplier).to_integral_value(rounding=ROUND_CEILING))
            out.append(replace(r, quantity=q))
    return tuple(out)


def apply_events(snapshot: NetworkSnapshot, events: Sequence[ScenarioEvent]) -> NetworkSnapshot:
    """Return a transformed copy; events apply in order and the input is never modified."""
    facilities = {f.facility_id: f for f in snapshot.facilities}
    routes = list(snapshot.routes)
    pairs = {(p.facility_id, p.medicine_id): p.data for p in snapshot.pairs}
    inbound_pairs: dict[str, set[tuple[str, str]]] = {}
    batch_pairs: dict[str, set[tuple[str, str]]] = {}
    for pair_key, data in pairs.items():
        for inbound_event in data.inbound:
            inbound_pairs.setdefault(inbound_event.source_id, set()).add(pair_key)
        for batch in data.batches:
            batch_pairs.setdefault(batch.batch_id, set()).add(pair_key)
    route_indexes = {
        snapshot_route.route.route_id: index for index, snapshot_route in enumerate(snapshot.routes)
    }
    route_indexes_by_facility: dict[str, set[int]] = {}
    for index, snapshot_route in enumerate(snapshot.routes):
        route_indexes_by_facility.setdefault(snapshot_route.from_facility_id, set()).add(index)
        route_indexes_by_facility.setdefault(snapshot_route.to_facility_id, set()).add(index)

    for e in events:
        if isinstance(e, DemandSurge):
            key = (e.facility_id, e.medicine_id)
            data = pairs[key]
            pairs[key] = replace(data, consumption=_surge(data.consumption, e.multiplier))
        elif isinstance(e, SupplierDelay):
            for key in inbound_pairs.get(e.shipment_id, ()):
                data = pairs[key]
                pairs[key] = replace(
                    data,
                    inbound=tuple(
                        replace(
                            ev,
                            expected_arrival_date=ev.expected_arrival_date.fromordinal(
                                ev.expected_arrival_date.toordinal() + e.delay_days
                            ),
                        )
                        if ev.source_id == e.shipment_id
                        else ev
                        for ev in data.inbound
                    ),
                )
        elif isinstance(e, FacilityOutage):
            facilities[e.facility_id] = replace(
                facilities[e.facility_id], status=FacilityStatus.TEMPORARILY_CLOSED
            )
            for route_index in route_indexes_by_facility.get(e.facility_id, ()):
                snapshot_route = routes[route_index]
                routes[route_index] = replace(
                    snapshot_route,
                    route=replace(snapshot_route.route, status=RouteStatus.UNAVAILABLE),
                )
        elif isinstance(e, BatchRecall):
            for key in batch_pairs.get(e.batch_id, ()):
                data = pairs[key]
                pairs[key] = replace(
                    data,
                    batches=tuple(
                        replace(b, status=BatchStatus.RECALLED) if b.batch_id == e.batch_id else b
                        for b in data.batches
                    ),
                )
        else:  # RouteDisruption
            route_index = route_indexes[e.route_id]
            routes[route_index] = _disrupt(routes[route_index], e)

    return NetworkSnapshot(
        as_of=snapshot.as_of,
        facilities=tuple(facilities[f.facility_id] for f in snapshot.facilities),
        medicines=snapshot.medicines,
        routes=tuple(routes),
        pairs=tuple(
            SnapshotPair(p.facility_id, p.medicine_id, pairs[(p.facility_id, p.medicine_id)])
            for p in snapshot.pairs
        ),
    )


def _disrupt(r: SnapshotRoute, e: RouteDisruption) -> SnapshotRoute:
    if e.mode == "unavailable":
        return replace(r, route=replace(r.route, status=RouteStatus.UNAVAILABLE))
    return replace(
        r, route=replace(r.route, transit_days=r.route.transit_days + (e.extra_days or 0))
    )


# ---------------------------------------------------------------------------
# Canonical compact document and hash (SC5, SC6)
# ---------------------------------------------------------------------------


def canonical_json(document: Any) -> str:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_hex(document: Any) -> str:
    return hashlib.sha256(canonical_json(document).encode("ascii")).hexdigest()


def _consumption_digest(records: Sequence[ConsumptionRecord]) -> dict[str, Any]:
    rows = [[r.day.isoformat(), r.quantity, r.data_status.value] for r in records]
    return {
        "records": len(rows),
        "units": sum(r.quantity or 0 for r in records),
        "first": rows[0][0] if rows else None,
        "last": rows[-1][0] if rows else None,
        "sha256": sha256_hex(rows),
    }


def snapshot_document(snapshot: NetworkSnapshot) -> dict[str, Any]:
    """Compact JSON-safe snapshot; consumption is reduced to a count, a sum and a digest."""
    return {
        "as_of": snapshot.as_of.isoformat(),
        "facilities": [
            [f.facility_id, f.code, f.status.value, f.has_cold_chain_storage]
            for f in snapshot.facilities
        ],
        "medicines": [
            [m.medicine_id, m.storage_requirement.value, m.presentation_verified]
            for m in snapshot.medicines
        ],
        "routes": [
            [
                r.route.route_id,
                r.from_facility_id,
                r.to_facility_id,
                r.route.transit_days,
                r.route.cold_chain_capable,
                r.route.status.value,
            ]
            for r in snapshot.routes
        ],
        "pairs": [
            {
                "facility_id": p.facility_id,
                "medicine_id": p.medicine_id,
                "batches": [
                    [
                        b.batch_id,
                        b.batch_number,
                        b.expires_on.isoformat() if b.expires_on else None,
                        b.on_hand,
                        b.reserved,
                        b.status.value,
                    ]
                    for b in p.data.batches
                ],
                "inbound": [
                    [
                        i.source_type.value,
                        i.source_id,
                        i.quantity,
                        i.expected_arrival_date.isoformat(),
                        i.shipment_status.value if i.shipment_status else None,
                        i.transfer_status.value if i.transfer_status else None,
                    ]
                    for i in p.data.inbound
                ],
                "suppliers": [
                    [
                        s.supplier_id,
                        s.supplier_active,
                        s.lead_time_days,
                        s.effective_from.isoformat(),
                        s.effective_to.isoformat() if s.effective_to else None,
                        s.minimum_order_quantity,
                        s.pack_size,
                    ]
                    for s in p.data.supplier_options
                ],
                "consumption": _consumption_digest(p.data.consumption),
            }
            for p in snapshot.pairs
        ],
    }


# ---------------------------------------------------------------------------
# Evaluation (SC3)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RecommendedAction:
    type: str  # "redistribution" | "procurement" | "none"
    donor_id: str | None = None
    quantity: int | None = None


@dataclass(frozen=True, slots=True)
class PairOutcome:
    facility_id: str
    medicine_id: str
    risk_level: StockoutRiskLevel
    stockout_date: date | None
    days_of_cover: Decimal | None
    unmet_units: int
    expiry_residual_units: int
    procurement_units: int
    action: RecommendedAction


@dataclass(frozen=True, slots=True)
class Evaluation:
    outcomes: tuple[PairOutcome, ...]
    warnings: tuple[DomainWarning, ...]


def _donor_inputs(
    facilities: Mapping[str, FacilityInfo],
    routes: Mapping[tuple[str, str], RouteInfo],
    pairs_by_medicine: Mapping[str, tuple[SnapshotPair, ...]],
    recipient_id: str,
    medicine_id: str,
) -> list[DonorInput]:
    return [
        DonorInput(facilities[p.facility_id], routes.get((p.facility_id, recipient_id)), p.data)
        for p in pairs_by_medicine.get(medicine_id, ())
        if p.facility_id != recipient_id and p.data.batches
    ]


def evaluate_snapshot(snapshot: NetworkSnapshot, policy: Policy, horizon_days: int) -> Evaluation:
    """Run the live engines on every pair; actions only for critical/high pairs."""
    validate_horizon(horizon_days)
    facilities = {f.facility_id: f for f in snapshot.facilities}
    medicines = {m.medicine_id: m for m in snapshot.medicines}
    routes = {(r.from_facility_id, r.to_facility_id): r.route for r in snapshot.routes}
    pairs_by_medicine_lists: dict[str, list[SnapshotPair]] = {}
    for pair in snapshot.pairs:
        pairs_by_medicine_lists.setdefault(pair.medicine_id, []).append(pair)
    pairs_by_medicine = {
        medicine_id: tuple(pairs) for medicine_id, pairs in pairs_by_medicine_lists.items()
    }
    outcomes: list[PairOutcome] = []
    warnings: list[DomainWarning] = []
    as_of = snapshot.as_of
    for p in snapshot.pairs:
        d = p.data
        forecast = forecast_stockout(
            as_of=as_of,
            batches=d.batches,
            consumption=d.consumption,
            inbound=d.inbound,
            supplier_options=d.supplier_options,
            policy=policy,
            horizon_days=horizon_days,
        )
        expiry = assess_expiry_from_demand(
            as_of=as_of,
            batches=d.batches,
            inbound=d.inbound,
            policy=policy,
            demand=forecast.demand,
        )
        proc = recommend_procurement_from_forecast(
            as_of=as_of,
            batches=d.batches,
            inbound=d.inbound,
            supplier_options=d.supplier_options,
            policy=policy,
            forecast=forecast,
        )
        warnings.extend(forecast.warnings)
        proc_units = (
            proc.suggested_order_quantity or 0
            if proc.recommendation_status is ProcurementRecommendationStatus.ORDER_RECOMMENDED
            else 0
        )
        action = RecommendedAction("none")
        if forecast.risk_level in ACTION_RISKS:
            action = _recommend(
                snapshot,
                facilities,
                medicines,
                routes,
                pairs_by_medicine,
                p,
                policy,
                horizon_days,
                proc_units,
            )
        outcomes.append(
            PairOutcome(
                facility_id=p.facility_id,
                medicine_id=p.medicine_id,
                risk_level=forecast.risk_level,
                stockout_date=forecast.projected_stockout_date,
                days_of_cover=forecast.days_of_cover,
                unmet_units=(
                    ceil_units(forecast.projection.total_unmet)
                    if forecast.projection is not None
                    else 0
                ),
                expiry_residual_units=expiry.total_projected_residual or 0,
                procurement_units=proc_units,
                action=action,
            )
        )
    return Evaluation(tuple(outcomes), tuple({w.code: w for w in warnings}.values()))


def _recommend(
    snapshot: NetworkSnapshot,
    facilities: Mapping[str, FacilityInfo],
    medicines: Mapping[str, MedicineInfo],
    routes: Mapping[tuple[str, str], RouteInfo],
    pairs_by_medicine: Mapping[str, tuple[SnapshotPair, ...]],
    pair: SnapshotPair,
    policy: Policy,
    horizon_days: int,
    procurement_units: int,
) -> RecommendedAction:
    result = find_redistribution_options(
        as_of=snapshot.as_of,
        recipient=facilities[pair.facility_id],
        recipient_data=pair.data,
        medicine=medicines[pair.medicine_id],
        donors=_donor_inputs(
            facilities,
            routes,
            pairs_by_medicine,
            pair.facility_id,
            pair.medicine_id,
        ),
        policy=policy,
        horizon_days=horizon_days,
    )
    for c in result.candidates:
        if c.status is CandidateStatus.FEASIBLE and c.transfer_quantity > 0:
            return RecommendedAction("redistribution", c.donor.facility_id, c.transfer_quantity)
    if procurement_units > 0:
        return RecommendedAction("procurement", None, procurement_units)
    return RecommendedAction("none")


def is_changed(baseline: PairOutcome, scenario: PairOutcome) -> bool:
    """SC4: a pair is changed when risk, stockout date or recommended action differs."""
    return (
        baseline.risk_level is not scenario.risk_level
        or baseline.stockout_date != scenario.stockout_date
        or baseline.action != scenario.action
    )


def is_newly_critical_or_high(baseline: PairOutcome, scenario: PairOutcome) -> bool:
    return scenario.risk_level in ACTION_RISKS and baseline.risk_level not in ACTION_RISKS
