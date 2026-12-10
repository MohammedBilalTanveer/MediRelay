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
from functools import partial
from statistics import median

from app.core.policy import DEFAULT_POLICY
from scripts.benchmark_workloads import (
    AS_OF,
    HISTORY_DAYS,
    build_redistribution_case,
    build_scenario_snapshot,
    build_workload,
    measure_forecasting,
    measure_procurement,
    measure_redistribution_case,
    measure_scenario,
    measure_strategy_case,
    p95,
    time_repeated,
)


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


def _parse_args() -> argparse.Namespace:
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
    return args


def _pair_profile(pair_count: int, repeats: int, memory: bool) -> dict[str, int | float]:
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
        elapsed, elapsed_p95, output_count = time_repeated(operation, repeats)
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
        "scenario_pairs_per_second": round(pair_count / timings["scenario_baseline_and_event"], 2),
        "scenario_changed_pairs": output_counts["scenario_baseline_and_event"],
    }
    for key, timing_name in (
        ("forecast_p95_seconds", "forecasting_p95"),
        ("procurement_p95_seconds", "procurement_p95"),
        ("scenario_p95_seconds", "scenario_baseline_and_event_p95"),
    ):
        if timing_name in timings:
            profile[key] = timings[timing_name]
    if memory:
        profile["scenario_peak_traced_mib"] = _scenario_peak_mib(pair_count)
    return profile


def _scenario_peak_mib(pair_count: int) -> float:
    tracemalloc.start()
    measured_workload = build_workload(pair_count)
    measured_snapshot = build_scenario_snapshot(measured_workload)
    measure_scenario(measured_snapshot, DEFAULT_POLICY)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return round(peak_bytes / (1024 * 1024), 2)


def _donor_profile(donor_count: int, repeats: int) -> dict[str, int | float]:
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
        repeats,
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
        repeats,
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
    return donor_profile


def main() -> int:
    args = _parse_args()
    report: dict[str, object] = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "as_of": AS_OF.isoformat(),
        "history_days_per_pair": HISTORY_DAYS,
        "batches_per_pair": 2,
        "active_suppliers_per_pair": 1,
        "inbound_events_per_pair": 0,
        "repeats": args.repeats,
        "pair_profiles": [_pair_profile(n, args.repeats, args.memory) for n in args.pairs],
        "donor_profiles": [_donor_profile(n, args.repeats) for n in args.donors],
    }
    if args.include_api:
        report["read_only_api_profiles"] = benchmark_api(args.repeats)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
