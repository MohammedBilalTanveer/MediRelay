"""Pure scenario pair evaluation and recommendation selection."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.algorithms.enums import (
    CandidateStatus,
    ProcurementRecommendationStatus,
    StockoutRiskLevel,
)
from app.algorithms.expiry import assess_expiry_from_demand
from app.algorithms.forecasting import forecast_stockout
from app.algorithms.procurement import recommend_procurement_from_forecast
from app.algorithms.redistribution import (
    DonorInput,
    FacilityInfo,
    MedicineInfo,
    RouteInfo,
    ceil_units,
    find_redistribution_options,
)
from app.algorithms.scenario_events import validate_horizon
from app.algorithms.scenario_snapshot import (
    NetworkSnapshot,
    SnapshotPair,
)
from app.algorithms.types import DomainWarning, Policy

__all__ = [
    "Evaluation",
    "PairOutcome",
    "RecommendedAction",
    "evaluate_snapshot",
    "forecast_stockout",
    "is_changed",
    "is_newly_critical_or_high",
]

ACTION_RISKS = (StockoutRiskLevel.CRITICAL, StockoutRiskLevel.HIGH)


@dataclass(frozen=True, slots=True)
class RecommendedAction:
    type: str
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
        DonorInput(
            facilities[pair.facility_id],
            routes.get((pair.facility_id, recipient_id)),
            pair.data,
        )
        for pair in pairs_by_medicine.get(medicine_id, ())
        if pair.facility_id != recipient_id and pair.data.batches
    ]


def evaluate_snapshot(
    snapshot: NetworkSnapshot,
    policy: Policy,
    horizon_days: int,
) -> Evaluation:
    validate_horizon(horizon_days)
    facilities = {facility.facility_id: facility for facility in snapshot.facilities}
    medicines = {medicine.medicine_id: medicine for medicine in snapshot.medicines}
    routes = {
        (snapshot_route.from_facility_id, snapshot_route.to_facility_id): snapshot_route.route
        for snapshot_route in snapshot.routes
    }
    pairs_by_medicine_lists: dict[str, list[SnapshotPair]] = {}
    for pair in snapshot.pairs:
        pairs_by_medicine_lists.setdefault(pair.medicine_id, []).append(pair)
    pairs_by_medicine = {
        medicine_id: tuple(pairs) for medicine_id, pairs in pairs_by_medicine_lists.items()
    }
    outcomes: list[PairOutcome] = []
    warnings: list[DomainWarning] = []
    for pair in snapshot.pairs:
        data = pair.data
        forecast = forecast_stockout(
            as_of=snapshot.as_of,
            batches=data.batches,
            consumption=data.consumption,
            inbound=data.inbound,
            supplier_options=data.supplier_options,
            policy=policy,
            horizon_days=horizon_days,
        )
        expiry = assess_expiry_from_demand(
            as_of=snapshot.as_of,
            batches=data.batches,
            inbound=data.inbound,
            policy=policy,
            demand=forecast.demand,
        )
        procurement = recommend_procurement_from_forecast(
            as_of=snapshot.as_of,
            batches=data.batches,
            inbound=data.inbound,
            supplier_options=data.supplier_options,
            policy=policy,
            forecast=forecast,
        )
        warnings.extend(forecast.warnings)
        procurement_units = (
            procurement.suggested_order_quantity or 0
            if procurement.recommendation_status
            is ProcurementRecommendationStatus.ORDER_RECOMMENDED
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
                pair,
                policy,
                horizon_days,
                procurement_units,
            )
        outcomes.append(
            PairOutcome(
                facility_id=pair.facility_id,
                medicine_id=pair.medicine_id,
                risk_level=forecast.risk_level,
                stockout_date=forecast.projected_stockout_date,
                days_of_cover=forecast.days_of_cover,
                unmet_units=(
                    ceil_units(forecast.projection.total_unmet)
                    if forecast.projection is not None
                    else 0
                ),
                expiry_residual_units=expiry.total_projected_residual or 0,
                procurement_units=procurement_units,
                action=action,
            )
        )
    return Evaluation(
        tuple(outcomes),
        tuple({warning.code: warning for warning in warnings}.values()),
    )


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
    for candidate in result.candidates:
        if candidate.status is CandidateStatus.FEASIBLE and candidate.transfer_quantity > 0:
            return RecommendedAction(
                "redistribution",
                candidate.donor.facility_id,
                candidate.transfer_quantity,
            )
    if procurement_units > 0:
        return RecommendedAction("procurement", None, procurement_units)
    return RecommendedAction("none")


def is_changed(baseline: PairOutcome, scenario: PairOutcome) -> bool:
    return (
        baseline.risk_level is not scenario.risk_level
        or baseline.stockout_date != scenario.stockout_date
        or baseline.action != scenario.action
    )


def is_newly_critical_or_high(
    baseline: PairOutcome,
    scenario: PairOutcome,
) -> bool:
    return scenario.risk_level in ACTION_RISKS and baseline.risk_level not in ACTION_RISKS
