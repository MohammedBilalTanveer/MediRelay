"""Stockout forecasts for (facility, medicine) pairs: repository inputs -> pure engine (S1-S6)."""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Collection, Iterable
from datetime import date

from sqlalchemy.orm import Session

from app.algorithms.enums import AlgorithmVersion, StockoutRiskLevel
from app.algorithms.forecasting import forecast_stockout
from app.algorithms.types import DomainWarning, Policy, StockoutForecast
from app.core.policy import policy_public_dict
from app.repositories.analytics_inputs import PairInputs, load_pair_inputs
from app.schemas.refs import AnalyticsMeta, RiskCounts, WarningItem

PairKey = tuple[uuid.UUID, uuid.UUID]

STANDARD_ASSUMPTIONS: tuple[str, ...] = (
    "Demand is the recency-weighted average daily consumption of recorded days (F1-F6).",
    "Stock is consumed first-expiry-first-out; expired and blocked batches are never usable.",
    "Only confirmed inbound that is not overdue is counted (Q9, Q12).",
)
STANDARD_LIMITATIONS: tuple[str, ...] = (
    "All facilities, medicines and records are synthetic.",
    "Deterministic baseline: no seasonality, trend or machine-learning model.",
    "Decision support only: recommendations need human review and approval.",
)


def forecast_pairs(
    session: Session,
    as_of: date,
    policy: Policy,
    *,
    facility_ids: Collection[uuid.UUID] | None = None,
    medicine_ids: Collection[uuid.UUID] | None = None,
    horizon_days: int | None = None,
) -> dict[PairKey, tuple[PairInputs, StockoutForecast]]:
    inputs = load_pair_inputs(session, as_of, facility_ids=facility_ids, medicine_ids=medicine_ids)
    return forecast_pairs_from_inputs(inputs, as_of, policy, horizon_days=horizon_days)


def forecast_pairs_from_inputs(
    inputs: dict[PairKey, PairInputs],
    as_of: date,
    policy: Policy,
    *,
    horizon_days: int | None = None,
) -> dict[PairKey, tuple[PairInputs, StockoutForecast]]:
    """Calculate forecasts for an already-loaded request-scoped pair mapping."""
    return {
        key: (
            pair,
            forecast_stockout(
                as_of=as_of,
                batches=pair.batches,
                consumption=pair.consumption,
                inbound=pair.inbound,
                supplier_options=pair.supplier_options,
                policy=policy,
                horizon_days=horizon_days,
            ),
        )
        for key, pair in inputs.items()
    }


def risk_counts(levels: Iterable[StockoutRiskLevel]) -> RiskCounts:
    counts = Counter(levels)
    return RiskCounts(**{level.value: counts.get(level, 0) for level in StockoutRiskLevel})


def risk_counts_by_facility(
    forecasts: dict[PairKey, tuple[PairInputs, StockoutForecast]],
) -> dict[uuid.UUID, RiskCounts]:
    levels: dict[uuid.UUID, list[StockoutRiskLevel]] = {}
    for (facility_id, _), (_, forecast) in forecasts.items():
        levels.setdefault(facility_id, []).append(forecast.risk_level)
    return {facility_id: risk_counts(values) for facility_id, values in levels.items()}


def analytics_meta(
    as_of: date,
    algorithm_version: AlgorithmVersion,
    policy: Policy,
    *,
    warnings: Iterable[DomainWarning] = (),
    reason_codes: Iterable[str] = (),
) -> AnalyticsMeta:
    """DOMAIN_RULES §17 envelope; warnings and reason codes are de-duplicated in stable order."""
    unique_warnings = {w.code: w for w in warnings}
    return AnalyticsMeta(
        as_of=as_of,
        algorithm_version=algorithm_version.value,
        policy=policy_public_dict(policy),
        assumptions=list(STANDARD_ASSUMPTIONS),
        limitations=list(STANDARD_LIMITATIONS),
        warnings=[WarningItem(code=w.code, message=w.message) for w in unique_warnings.values()],
        reason_codes=list(dict.fromkeys(str(c) for c in reason_codes)),
    )
