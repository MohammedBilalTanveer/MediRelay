"""Reproducible benchmarks for pure analytics and optional read-only API workloads.

Pure workloads never touch a database. The optional API benchmark requires a local PostgreSQL
database whose name ends in ``_test`` and only sends GET requests. See docs/TEST_PLAN.md.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
import tracemalloc
from collections.abc import Callable
from datetime import date, timedelta
from functools import partial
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
from app.core.policy import DEFAULT_POLICY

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


def benchmark_api(repeats: int) -> list[dict[str, int | float | str]]:
    """Measure read-only endpoints on an explicitly isolated local test database."""
    database_url = os.environ.get("TEST_DATABASE_URL")
    if not database_url:
        raise RuntimeError("--include-api requires TEST_DATABASE_URL.")

    # API mode only: the default run stays database-free and does not import the web app.
    from fastapi.testclient import TestClient  # noqa: PLC0415
    from sqlalchemy import event  # noqa: PLC0415
    from sqlalchemy.engine import make_url  # noqa: PLC0415

    from app.core.config import Settings  # noqa: PLC0415
    from app.db.session import Database  # noqa: PLC0415
    from app.main import create_app  # noqa: PLC0415

    parsed_url = make_url(database_url)
    if (
        parsed_url.get_backend_name() != "postgresql"
        or parsed_url.host not in ("127.0.0.1", "localhost")
        or not (parsed_url.database or "").endswith("_test")
    ):
        raise RuntimeError(
            "--include-api permits only a local PostgreSQL database with a name ending in '_test'."
        )

    settings = Settings(
        _env_file=None,
        app_env="test",
        app_mode="readonly",
        database_url=database_url,
    )
    database = Database(database_url, connect_timeout_seconds=3)
    query_count = [0]

    def count_query(*_: object) -> None:
        query_count[0] += 1

    endpoints = (
        ("dashboard", "/api/v1/dashboard/summary?window_days=30"),
        ("forecasts", "/api/v1/forecasts/stockout?page_size=25"),
        ("procurement", "/api/v1/procurement/recommendations?page_size=25"),
        ("inventory", "/api/v1/inventory?page_size=25"),
        ("expiry", "/api/v1/expiry/risks?page_size=25"),
    )
    results: list[dict[str, int | float | str]] = []
    event.listen(database.engine, "before_cursor_execute", count_query)
    try:
        with TestClient(create_app(settings, database=database)) as client:
            for name, path in endpoints:
                durations: list[float] = []
                query_counts: list[int] = []
                response_bytes = 0
                for _ in range(1):
                    response = client.get(path)
                    if response.status_code != 200:
                        raise RuntimeError(f"GET {path} returned HTTP {response.status_code}.")
                for _ in range(repeats):
                    previous_queries = query_count[0]
                    started = time.perf_counter()
                    response = client.get(path)
                    durations.append(time.perf_counter() - started)
                    if response.status_code != 200:
                        raise RuntimeError(f"GET {path} returned HTTP {response.status_code}.")
                    response_bytes = len(response.content)
                    query_counts.append(query_count[0] - previous_queries)
                result: dict[str, int | float | str] = {
                    "endpoint": name,
                    "median_seconds": round(median(durations), 4),
                    "median_sql_queries": int(median(query_counts)),
                    "response_bytes": response_bytes,
                }
                latency_p95 = p95(durations)
                if latency_p95 is not None:
                    result["p95_seconds"] = round(latency_p95, 4)
                results.append(result)
    finally:
        event.remove(database.engine, "before_cursor_execute", count_query)
        database.dispose()
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, nargs="+", default=[271, 1000, 5000])
    parser.add_argument("--donors", type=int, nargs="+", default=[5, 15, 30])
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument(
        "--memory", action="store_true", help="Trace peak Python memory per pair profile."
    )
    parser.add_argument(
        "--include-api",
        action="store_true",
        help="Benchmark read-only API endpoints using local TEST_DATABASE_URL ending in _test.",
    )
    args = parser.parse_args()
    if (
        args.repeats < 1
        or any(size < 1 for size in args.pairs)
        or any(size < 1 for size in args.donors)
    ):
        parser.error("--repeats, every --pairs value, and every --donors value must be positive")

    report: dict[str, object] = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "as_of": AS_OF.isoformat(),
        "history_days_per_pair": HISTORY_DAYS,
        "batches_per_pair": 2,
        "active_suppliers_per_pair": 1,
        "inbound_events_per_pair": 0,
        "repeats": args.repeats,
        "pair_profiles": [],
        "donor_profiles": [],
    }
    pair_profiles: list[dict[str, int | float]] = []
    for pair_count in args.pairs:
        setup_started = time.perf_counter()
        workload = build_workload(pair_count)
        snapshot = build_scenario_snapshot(workload)
        setup_seconds = time.perf_counter() - setup_started

        timings: dict[str, float] = {}
        output_counts: dict[str, int] = {}
        for name, operation in (
            (
                "forecasting",
                partial(measure_forecasting, workload, DEFAULT_POLICY),
            ),
            ("procurement", partial(measure_procurement, workload, DEFAULT_POLICY)),
            (
                "scenario_baseline_and_event",
                partial(measure_scenario, snapshot, DEFAULT_POLICY),
            ),
        ):
            elapsed, elapsed_p95, output_count = time_repeated(operation, args.repeats)
            timings[name] = round(elapsed, 4)
            if elapsed_p95 is not None:
                timings[f"{name}_p95"] = round(elapsed_p95, 4)
            output_counts[name] = output_count

        profile: dict[str, int | float] = {
            "pairs": pair_count,
            "facilities": len(snapshot.facilities),
            "medicines": len(snapshot.medicines),
            "routes": len(snapshot.routes),
            "setup_seconds": round(setup_seconds, 4),
            "forecast_median_seconds": timings["forecasting"],
            "forecast_pairs_per_second": round(pair_count / timings["forecasting"], 2),
            "forecast_high_or_critical": output_counts["forecasting"],
            "procurement_median_seconds": timings["procurement"],
            "procurement_pairs_per_second": round(pair_count / timings["procurement"], 2),
            "order_recommendations": output_counts["procurement"],
            "scenario_median_seconds": timings["scenario_baseline_and_event"],
            "scenario_pairs_per_second": round(
                pair_count / timings["scenario_baseline_and_event"], 2
            ),
            "scenario_changed_pairs": output_counts["scenario_baseline_and_event"],
        }
        for key, timing_name in (
            ("forecast_p95_seconds", "forecasting_p95"),
            ("procurement_p95_seconds", "procurement_p95"),
            ("scenario_p95_seconds", "scenario_baseline_and_event_p95"),
        ):
            if timing_name in timings:
                profile[key] = timings[timing_name]
        if args.memory:
            tracemalloc.start()
            measured_workload = build_workload(pair_count)
            measured_snapshot = build_scenario_snapshot(measured_workload)
            measure_scenario(measured_snapshot, DEFAULT_POLICY)
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            profile["scenario_peak_traced_mib"] = round(peak_bytes / (1024 * 1024), 2)
        pair_profiles.append(profile)
    report["pair_profiles"] = pair_profiles

    donor_profiles: list[dict[str, int | float]] = []
    for donor_count in args.donors:
        recipient, recipient_data, medicine, donors = build_redistribution_case(donor_count)
        redistribution_seconds, redistribution_p95, candidates = time_repeated(
            partial(
                measure_redistribution_case,
                recipient,
                recipient_data,
                medicine,
                donors,
                DEFAULT_POLICY,
            ),
            args.repeats,
        )
        strategy_seconds, strategy_p95, plans = time_repeated(
            partial(
                measure_strategy_case,
                recipient,
                recipient_data,
                medicine,
                donors,
                DEFAULT_POLICY,
            ),
            args.repeats,
        )
        donor_profile: dict[str, int | float] = {
            "donors": donor_count,
            "redistribution_median_seconds": round(redistribution_seconds, 4),
            "candidates_evaluated": candidates,
            "strategy_median_seconds": round(strategy_seconds, 4),
            "strategy_plans": plans,
        }
        if redistribution_p95 is not None:
            donor_profile["redistribution_p95_seconds"] = round(redistribution_p95, 4)
        if strategy_p95 is not None:
            donor_profile["strategy_p95_seconds"] = round(strategy_p95, 4)
        donor_profiles.append(donor_profile)
    report["donor_profiles"] = donor_profiles
    if args.include_api:
        report["read_only_api_profiles"] = benchmark_api(args.repeats)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
