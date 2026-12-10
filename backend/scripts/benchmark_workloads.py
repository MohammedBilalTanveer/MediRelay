"""Synthetic workloads and timing helpers for `scripts.benchmark_analytics` (no database)."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import date, timedelta
from statistics import median, quantiles

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    FacilityStatus,
    ProcurementRecommendationStatus,
    RouteStatus,
    StockoutRiskLevel,
    StorageRequirement,
)
from app.algorithms.forecasting import forecast_stockout
from app.algorithms.procurement import recommend_procurement
from app.algorithms.redistribution import (
    DonorInput,
    FacilityInfo,
    MedicineInfo,
    PairData,
    RouteInfo,
    find_redistribution_options,
)
from app.algorithms.scenario import (
    NetworkSnapshot,
    RouteDisruption,
    SnapshotPair,
    SnapshotRoute,
    apply_events,
    evaluate_snapshot,
    is_changed,
)
from app.algorithms.strategy import compare_strategies
from app.algorithms.types import BatchState, ConsumptionRecord, Policy, SupplierOption

AS_OF = date(2026, 12, 7)
HISTORY_DAYS = 90
PairInput = tuple[tuple[BatchState, ...], tuple[ConsumptionRecord, ...], tuple[SupplierOption, ...]]


def build_workload(pair_count: int) -> list[PairInput]:
    """Create stable, representative inputs without touching a database."""
    workload: list[PairInput] = []
    for pair in range(pair_count):
        batches = (
            BatchState(
                batch_id=f"{pair}-usable",
                batch_number=f"LOT-{pair}-A",
                expires_on=AS_OF + timedelta(days=20 + pair % 120),
                on_hand=500 + pair % 200,
                reserved=pair % 17,
                status=BatchStatus.AVAILABLE,
            ),
            BatchState(
                batch_id=f"{pair}-recalled",
                batch_number=f"LOT-{pair}-R",
                expires_on=AS_OF + timedelta(days=60),
                on_hand=100,
                reserved=0,
                status=BatchStatus.RECALLED,
            ),
        )
        consumption = tuple(
            ConsumptionRecord(
                day=AS_OF - timedelta(days=age),
                quantity=12 + pair % 19 + age % 4,
                data_status=ConsumptionDataStatus.OBSERVED,
            )
            for age in range(HISTORY_DAYS, 0, -1)
        )
        suppliers = (
            SupplierOption(
                supplier_id=f"supplier-{pair % 4}",
                supplier_code=f"SUP-{pair % 4}",
                supplier_active=True,
                lead_time_days=14 + pair % 12,
                effective_from=AS_OF - timedelta(days=365),
                minimum_order_quantity=60,
                pack_size=20,
            ),
        )
        workload.append((batches, consumption, suppliers))
    return workload


def measure_forecasting(workload: list[PairInput], policy: Policy) -> int:
    high_risk = 0
    for batches, consumption, suppliers in workload:
        result = forecast_stockout(
            as_of=AS_OF,
            batches=batches,
            consumption=consumption,
            inbound=(),
            supplier_options=suppliers,
            policy=policy,
            horizon_days=30,
        )
        high_risk += result.risk_level in (StockoutRiskLevel.CRITICAL, StockoutRiskLevel.HIGH)
    return high_risk


def measure_procurement(workload: list[PairInput], policy: Policy) -> int:
    order_recommendations = 0
    for batches, consumption, suppliers in workload:
        result = recommend_procurement(
            as_of=AS_OF,
            batches=batches,
            consumption=consumption,
            inbound=(),
            supplier_options=suppliers,
            policy=policy,
        )
        order_recommendations += (
            result.recommendation_status is ProcurementRecommendationStatus.ORDER_RECOMMENDED
        )
    return order_recommendations


def build_scenario_snapshot(workload: list[PairInput]) -> NetworkSnapshot:
    pair_count = len(workload)
    facility_count = 15 if pair_count <= 271 else min(100, max(15, int((pair_count * 2) ** 0.5)))
    medicine_count = (pair_count + facility_count - 1) // facility_count
    facilities = tuple(
        FacilityInfo(f"facility-{i}", f"FAC-{i:03}", FacilityStatus.ACTIVE, True)
        for i in range(facility_count)
    )
    medicines = tuple(
        MedicineInfo(f"medicine-{i}", StorageRequirement.ROOM_TEMPERATURE)
        for i in range(medicine_count)
    )
    pairs = tuple(
        SnapshotPair(
            facility_id=facilities[i % facility_count].facility_id,
            medicine_id=medicines[i // facility_count].medicine_id,
            data=PairData(
                batches=tuple(
                    BatchState(
                        batch_id=batch.batch_id,
                        batch_number=batch.batch_number,
                        expires_on=batch.expires_on,
                        on_hand=100_000 if batch.status is BatchStatus.AVAILABLE else batch.on_hand,
                        reserved=0,
                        status=batch.status,
                    )
                    for batch in batches
                ),
                consumption=consumption,
                supplier_options=suppliers,
            ),
        )
        for i, (batches, consumption, suppliers) in enumerate(workload)
    )
    routes = tuple(
        SnapshotRoute(
            from_facility_id=source.facility_id,
            to_facility_id=target.facility_id,
            route=RouteInfo(
                route_id=f"route-{source.facility_id}-{target.facility_id}",
                transit_days=2,
                cold_chain_capable=True,
                status=RouteStatus.AVAILABLE,
            ),
        )
        for source in facilities
        for target in facilities
        if source.facility_id != target.facility_id
    )
    return NetworkSnapshot(AS_OF, facilities, medicines, routes, pairs)


def measure_scenario(snapshot: NetworkSnapshot, policy: Policy) -> int:
    baseline = evaluate_snapshot(snapshot, policy, horizon_days=30)
    route_id = snapshot.routes[0].route.route_id
    changed_snapshot = apply_events(
        snapshot, (RouteDisruption(route_id=route_id, mode="delay", extra_days=7),)
    )
    scenario = evaluate_snapshot(changed_snapshot, policy, horizon_days=30)
    return sum(
        is_changed(before, after)
        for before, after in zip(baseline.outcomes, scenario.outcomes, strict=True)
    )


def build_redistribution_case(
    donor_count: int,
) -> tuple[FacilityInfo, PairData, MedicineInfo, tuple[DonorInput, ...]]:
    recipient = FacilityInfo("recipient", "REC", FacilityStatus.ACTIVE, True)
    medicine = MedicineInfo("medicine", StorageRequirement.ROOM_TEMPERATURE)
    consumption = tuple(
        ConsumptionRecord(
            day=AS_OF - timedelta(days=age),
            quantity=20 + age % 3,
            data_status=ConsumptionDataStatus.OBSERVED,
        )
        for age in range(HISTORY_DAYS, 0, -1)
    )
    recipient_data = PairData(
        batches=(
            BatchState(
                "recipient-batch",
                "REC-LOT",
                AS_OF + timedelta(days=180),
                20,
                0,
                BatchStatus.AVAILABLE,
            ),
        ),
        consumption=consumption,
    )
    donors = tuple(
        DonorInput(
            facility=FacilityInfo(f"donor-{i}", f"DON-{i:03}", FacilityStatus.ACTIVE, True),
            route=RouteInfo(f"donor-route-{i}", 2 + i % 4, True, RouteStatus.AVAILABLE),
            data=PairData(
                batches=(
                    BatchState(
                        f"donor-batch-{i}",
                        f"DON-LOT-{i}",
                        AS_OF + timedelta(days=180 + i % 90),
                        5_000,
                        0,
                        BatchStatus.AVAILABLE,
                    ),
                ),
                consumption=consumption,
            ),
        )
        for i in range(donor_count)
    )
    return recipient, recipient_data, medicine, donors


def p95(values: list[float]) -> float | None:
    if len(values) < 5:
        return None
    return quantiles(values, n=20, method="inclusive")[18]


def time_repeated(operation: Callable[[], int], repeats: int) -> tuple[float, float | None, int]:
    durations: list[float] = []
    result = 0
    for _ in range(repeats):
        started = time.perf_counter()
        result = operation()
        durations.append(time.perf_counter() - started)
    return median(durations), p95(durations), result


def measure_redistribution_case(
    recipient: FacilityInfo,
    recipient_data: PairData,
    medicine: MedicineInfo,
    donors: tuple[DonorInput, ...],
    policy: Policy,
) -> int:
    result = find_redistribution_options(
        as_of=AS_OF,
        recipient=recipient,
        recipient_data=recipient_data,
        medicine=medicine,
        donors=donors,
        policy=policy,
    )
    return len(result.candidates)


def measure_strategy_case(
    recipient: FacilityInfo,
    recipient_data: PairData,
    medicine: MedicineInfo,
    donors: tuple[DonorInput, ...],
    policy: Policy,
) -> int:
    result = compare_strategies(
        as_of=AS_OF,
        recipient=recipient,
        recipient_data=recipient_data,
        medicine=medicine,
        donors=donors,
        policy=policy,
    )
    return len(result.plans)
