"""Seed historical consumption, missing/imputed values and demand anomalies."""

from __future__ import annotations

import random
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.algorithms.enums import ConsumptionDataStatus
from app.seed import scenarios
from app.seed.pairs import generic_adc
from app.seed.plan import HISTORY_DAYS, NOISE_SEED, SOURCE_TYPE, SeedContext, pair_key, seed_id
from app.seed.scenarios import PairSpec


def _half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def build_consumption(context: SeedContext, pairs: list[tuple[str, str]]) -> None:
    rng = random.Random(NOISE_SEED)  # noqa: S311 - deterministic synthetic data, not crypto
    explicit = {pair_key(pair.facility, pair.medicine): pair for pair in scenarios.EXPLICIT_PAIRS}
    anomalies = {
        (facility_code, medicine_code): (spike, drop)
        for facility_code, medicine_code, spike, drop in scenarios.DEMAND_ANOMALIES
    }
    for facility_code, medicine_code in pairs:
        spec = explicit.get(pair_key(facility_code, medicine_code))
        values = {
            days_ago: _consumption_value(
                context,
                spec,
                facility_code,
                medicine_code,
                days_ago,
                rng,
            )
            for days_ago in range(HISTORY_DAYS, 0, -1)
        }
        anomaly = anomalies.get((facility_code, medicine_code))
        if anomaly is not None:
            spike, drop = anomaly
            status, spike_quantity = values[spike]
            _, drop_quantity = values[drop]
            if spec is not None or spike_quantity is None or drop_quantity is None:
                raise ValueError(f"anomaly pair {facility_code}|{medicine_code} must be generic")
            values[spike] = (status, spike_quantity + drop_quantity)
            values[drop] = (status, 0)
        for days_ago in range(HISTORY_DAYS, 0, -1):
            status, quantity = values[days_ago]
            if status is None:
                continue
            context.plan.rows["consumption_records"].append(
                {
                    "id": seed_id(
                        "consumption",
                        f"{facility_code}|{medicine_code}|{days_ago}",
                    ),
                    "facility_id": context.plan.facility_ids[facility_code],
                    "medicine_id": context.plan.medicine_ids[medicine_code],
                    "consumption_date": context.business_date - timedelta(days=days_ago),
                    "quantity_consumed": quantity,
                    "data_status": status.value,
                    "source_type": SOURCE_TYPE,
                }
            )


def _consumption_value(
    context: SeedContext,
    spec: PairSpec | None,
    facility_code: str,
    medicine_code: str,
    days_ago: int,
    rng: random.Random,
) -> tuple[ConsumptionDataStatus | None, int | None]:
    if spec is None:
        adc = generic_adc(context, facility_code, medicine_code)
        noise = rng.randint(-15, 15)
        return (
            ConsumptionDataStatus.OBSERVED,
            _half_up(Decimal(adc * (100 + noise)) / 100),
        )
    if spec.pattern == "sparse":
        if days_ago in scenarios.SPARSE_OBSERVED:
            return ConsumptionDataStatus.OBSERVED, scenarios.SPARSE_OBSERVED[days_ago]
        if days_ago <= scenarios.SPARSE_MISSING_DAYS:
            return ConsumptionDataStatus.MISSING, None
        return None, None
    if spec.pattern == "imputed" and days_ago in scenarios.IMPUTED_DAYS:
        return ConsumptionDataStatus.IMPUTED, spec.daily
    return ConsumptionDataStatus.OBSERVED, spec.daily
