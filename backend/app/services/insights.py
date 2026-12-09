"""Demand anomalies, forecast backtest and resource equity (DOMAIN_RULES §20-§22).

Repository inputs -> pure engines. Nothing here mutates data; equity is diagnostic only.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.algorithms.anomaly import BASELINE_DAYS, detect_anomalies, without_anomalies
from app.algorithms.backtest import (
    HORIZON_DAYS,
    METHODS,
    PRIMARY_METHOD,
    MethodScore,
    backtest_origins,
    backtest_pair,
)
from app.algorithms.enums import (
    AlgorithmVersion,
    ReasonCode,
    StockoutRiskLevel,
    TransferStatus,
)
from app.algorithms.equity import FacilityEquityInput, assess_equity
from app.algorithms.forecasting import forecast_stockout
from app.algorithms.types import DomainWarning, Policy
from app.api.pagination import PageParams
from app.models import Facility, TransferProposal
from app.repositories.analytics_inputs import load_pair_inputs
from app.schemas.insights import (
    AnomalyPage,
    AnomalyRow,
    BacktestMethodScore,
    BacktestPairRow,
    BacktestReport,
    EquityReport,
    FacilityEquityRow,
)
from app.schemas.refs import FacilityRef, MedicineRef
from app.services.forecasting import analytics_meta, forecast_pairs
from app.services.refs import facility_ref

COMPLETED_TRANSFER_STATUSES = (
    TransferStatus.APPROVED,
    TransferStatus.DISPATCHED_SIMULATED,
    TransferStatus.RECEIVED_SIMULATED,
)


def _num(value: Decimal | None, places: int = 2) -> float | None:
    return None if value is None else round(float(value), places)


def _req(value: Decimal, places: int = 2) -> float:
    return round(float(value), places)


# ---------------------------------------------------------------------------- anomalies


def anomaly_page(
    session: Session,
    as_of: date,
    policy: Policy,
    facilities: dict[uuid.UUID, FacilityRef],
    medicines: dict[uuid.UUID, MedicineRef],
    paging: PageParams,
    *,
    facility_ids: Collection[uuid.UUID] | None = None,
    medicine_ids: Collection[uuid.UUID] | None = None,
) -> AnomalyPage:
    forecasts = forecast_pairs(
        session, as_of, policy, facility_ids=facility_ids, medicine_ids=medicine_ids
    )
    rows: list[AnomalyRow] = []
    insufficient = 0
    for (facility_id, medicine_id), (inputs, forecast) in forecasts.items():
        result = detect_anomalies(inputs.consumption, as_of)
        if result.baseline_insufficient:
            insufficient += 1
            continue
        if not result.points:
            continue
        flagged = {p.day for p in result.points}
        cleaned = forecast_stockout(
            as_of=as_of,
            batches=inputs.batches,
            consumption=without_anomalies(inputs.consumption, flagged),
            inbound=inputs.inbound,
            supplier_options=inputs.supplier_options,
            policy=policy,
        )
        for point in result.points:
            rows.append(
                AnomalyRow(
                    facility=facilities[facility_id],
                    medicine=medicines[medicine_id],
                    date=point.day,
                    observed_quantity=point.observed_quantity,
                    baseline_median=_req(point.baseline_median),
                    mad=_req(point.mad),
                    robust_z=_req(point.robust_z),
                    deviation_abs=_req(point.deviation_abs),
                    deviation_pct=_num(point.deviation_pct),
                    window_days=BASELINE_DAYS,
                    projected_stockout_date=forecast.projected_stockout_date,
                    projected_stockout_date_without_anomalies=cleaned.projected_stockout_date,
                    reason_codes=[point.reason_code.value],
                )
            )
    # A5: newest first, then strongest deviation, then stable codes.
    rows.sort(
        key=lambda r: (-r.date.toordinal(), -abs(r.robust_z), r.facility.code, r.medicine.code)
    )
    warnings = (
        [
            DomainWarning(
                ReasonCode.ANOMALY_BASELINE_INSUFFICIENT,
                f"{insufficient} facility-medicine pair(s) had too few observed days "
                "for an anomaly baseline (A1).",
            )
        ]
        if insufficient
        else []
    )
    meta = analytics_meta(as_of, AlgorithmVersion.ANOMALY, policy, warnings=warnings)
    meta = meta.model_copy(
        update={
            "assumptions": [
                "Robust z-score = 0.6745 x (day - baseline median) / MAD over the previous 28 "
                "observed days; |z| >= 3.5 is flagged (A1-A3).",
                "Only observed days are evaluated; imputed or missing days are never anomalies.",
            ],
            "limitations": [
                *meta.limitations,
                "Statistical deviation only: no clinical, outbreak or causal interpretation.",
            ],
        }
    )
    return AnomalyPage(
        items=rows[paging.offset : paging.offset + paging.page_size],
        total=len(rows),
        page=paging.page,
        page_size=paging.page_size,
        meta=meta,
    )


# ---------------------------------------------------------------------------- backtest


def backtest_report(
    session: Session,
    as_of: date,
    policy: Policy,
    facilities: dict[uuid.UUID, FacilityRef],
    medicines: dict[uuid.UUID, MedicineRef],
    paging: PageParams,
    *,
    facility_ids: Collection[uuid.UUID] | None = None,
    medicine_ids: Collection[uuid.UUID] | None = None,
) -> BacktestReport:
    inputs = load_pair_inputs(session, as_of, facility_ids=facility_ids, medicine_ids=medicine_ids)
    pooled = {m: MethodScore() for m in METHODS}
    pair_rows: list[BacktestPairRow] = []
    excluded = 0
    for (facility_id, medicine_id), pair in inputs.items():
        result = backtest_pair(pair.consumption, as_of, policy)
        if not result.sufficient:
            excluded += 1
            continue
        for method in METHODS:
            pooled[method] = pooled[method] + result.scores[method]
        primary = result.scores[PRIMARY_METHOD]
        mae = primary.mae if primary.mae is not None else Decimal(0)  # sufficient => points > 0
        pair_rows.append(
            BacktestPairRow(
                facility=facilities[facility_id],
                medicine=medicines[medicine_id],
                mae=_req(mae),
                wape=_num(primary.wape),
                evaluated_points=primary.points,
            )
        )
    pair_rows.sort(
        key=lambda r: (r.wape is None, -(r.wape or 0.0), r.facility.code, r.medicine.code)
    )
    warnings = (
        [
            DomainWarning(
                ReasonCode.BACKTEST_INSUFFICIENT_HISTORY,
                f"{excluded} facility-medicine pair(s) had fewer than 7 evaluated days and "
                "were excluded (BT4).",
            )
        ]
        if excluded
        else []
    )
    meta = analytics_meta(as_of, AlgorithmVersion.BACKTEST, policy, warnings=warnings)
    meta = meta.model_copy(
        update={
            "assumptions": [
                "Eight weekly rolling origins (D-56 ... D-7), each forecasting the next 7 days "
                "from history strictly before the origin (BT1).",
                "MAE = mean absolute daily error; WAPE = total absolute error / total actual "
                "demand (BT3).",
            ],
            "limitations": [
                *meta.limitations,
                "Accuracy is measured on synthetic history only and is not a real-world claim.",
            ],
        }
    )
    return BacktestReport(
        meta=meta,
        origins=list(backtest_origins(as_of)),
        horizon_days=HORIZON_DAYS,
        excluded_pairs=excluded,
        methods=[
            BacktestMethodScore(
                method=m,  # METHODS mirrors the BacktestMethod Literal
                mae=_num(pooled[m].mae),
                wape=_num(pooled[m].wape),
                evaluated_points=pooled[m].points,
            )
            for m in METHODS
        ],
        pairs=pair_rows[paging.offset : paging.offset + paging.page_size],
        total=len(pair_rows),
        page=paging.page,
        page_size=paging.page_size,
    )


# ---------------------------------------------------------------------------- equity


def equity_report(
    session: Session,
    as_of: date,
    policy: Policy,
    lookback_days: int,
    facility_ids: Collection[uuid.UUID] | None = None,
) -> EquityReport:
    facility_stmt = select(Facility).order_by(Facility.code)
    if facility_ids is not None:
        facility_stmt = facility_stmt.where(Facility.id.in_(facility_ids))
    facilities = list(session.scalars(facility_stmt))
    forecasts = forecast_pairs(session, as_of, policy, facility_ids=facility_ids)
    critical: dict[uuid.UUID, int] = {}
    high: dict[uuid.UUID, int] = {}
    for (facility_id, _), (_, forecast) in forecasts.items():
        if forecast.risk_level is StockoutRiskLevel.CRITICAL:
            critical[facility_id] = critical.get(facility_id, 0) + 1
        elif forecast.risk_level is StockoutRiskLevel.HIGH:
            high[facility_id] = high.get(facility_id, 0) + 1

    cutoff = datetime.combine(as_of - timedelta(days=lookback_days), time.min, tzinfo=UTC)
    completed = [s.value for s in COMPLETED_TRANSFER_STATUSES]

    def counts(
        column: InstrumentedAttribute[uuid.UUID], statuses: list[str], since: datetime | None
    ) -> dict[uuid.UUID, int]:
        stmt = select(column, func.count()).where(TransferProposal.status.in_(statuses))
        if facility_ids is not None:
            stmt = stmt.where(column.in_(facility_ids))
        if since is not None:
            stmt = stmt.where(TransferProposal.created_at >= since)
        return {fid: int(n) for fid, n in session.execute(stmt.group_by(column))}

    received = counts(TransferProposal.recipient_facility_id, completed, cutoff)
    sent = counts(TransferProposal.donor_facility_id, completed, cutoff)
    pending = counts(TransferProposal.recipient_facility_id, [TransferStatus.PROPOSED.value], None)

    assessed = assess_equity(
        [
            FacilityEquityInput(
                facility_id=str(f.id),
                critical_pairs=critical.get(f.id, 0),
                high_pairs=high.get(f.id, 0),
                transfers_received=received.get(f.id, 0),
                transfers_sent=sent.get(f.id, 0),
                inbound_pending=pending.get(f.id, 0),
            )
            for f in facilities
        ]
    )
    rows = [
        FacilityEquityRow(
            facility=facility_ref(f),
            region=f.region,
            priority_tier=f.priority_tier,
            critical_pairs=a.critical_pairs,
            high_pairs=a.high_pairs,
            share_of_network_critical_high_pct=float(a.share_of_network_critical_high_pct),
            transfers_received=a.transfers_received,
            transfers_sent=a.transfers_sent,
            inbound_pending=a.inbound_pending,
            underserved=a.underserved,
            reason_codes=[c.value for c in a.reason_codes],
        )
        for f, a in zip(facilities, assessed, strict=True)
    ]
    meta = analytics_meta(
        as_of,
        AlgorithmVersion.EQUITY,
        policy,
        reason_codes=[c for a in assessed for c in a.reason_codes],
    )
    meta = meta.model_copy(
        update={
            "assumptions": [
                "Counts of at-risk facility-medicine pairs and transfer proposals only; units "
                "are never summed across medicines (EQ1).",
                f"Transfers counted when approved, dispatched or received and created in the "
                f"last {lookback_days} days.",
            ],
            "limitations": [
                *meta.limitations,
                "Diagnostic only: never changes feasibility, ranking or quantities (EQ3).",
                "No demographic or clinical priority data exists in this demo.",
            ],
        }
    )
    return EquityReport(meta=meta, lookback_days=lookback_days, facilities=rows)
