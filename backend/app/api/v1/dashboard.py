"""Network overview (API_CONTRACT §3.3).

Reports counts per risk class only; units are never summed across medicines (C8).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select

from app.algorithms.anomaly import detect_anomalies
from app.algorithms.enums import (
    AlgorithmVersion,
    ExpiryRiskLevel,
    ProcurementRecommendationStatus,
    ProcurementStatus,
    TransferStatus,
)
from app.algorithms.forecasting import risk_sort_key
from app.algorithms.types import DomainWarning
from app.api.deps import ClockDep, DbSession, PolicyDep
from app.core.errors import NotFoundError
from app.models import AuditLog, Facility, Medicine, ProcurementProposal, TransferProposal
from app.schemas.consumption import WindowDays
from app.schemas.dashboard import (
    DashboardKpis,
    DashboardSummary,
    ExpiryRiskRow,
    FacilityHealth,
)
from app.services import stockout
from app.services.audit import audit_entry
from app.services.expiry import expiry_rows
from app.services.forecasting import analytics_meta, forecast_pairs, risk_counts
from app.services.insights import COMPLETED_TRANSFER_STATUSES
from app.services.procurement import procurement_rows
from app.services.refs import load_refs

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

TOP_N = 10
RECENT_N = 5
AT_RISK = (ExpiryRiskLevel.HIGH, ExpiryRiskLevel.MEDIUM)


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    facility_id: uuid.UUID | None = None,
    region: Annotated[str | None, Query(max_length=80)] = None,
    window_days: WindowDays = 30,
) -> DashboardSummary:
    as_of = clock.today()
    facilities, medicines = load_refs(session)
    facility_stmt = select(Facility.id).order_by(Facility.code)
    if facility_id is not None:
        if facility_id not in facilities:
            raise NotFoundError("Facility not found.")
        facility_stmt = facility_stmt.where(Facility.id == facility_id)
    if region:
        facility_stmt = facility_stmt.where(Facility.region == region)
    scope = list(session.scalars(facility_stmt))

    forecasts = forecast_pairs(session, as_of, policy, facility_ids=scope) if scope else {}
    rows = sorted(
        (
            stockout.risk_row(forecast, facilities[fid], medicines[mid])
            for (fid, mid), (_, forecast) in forecasts.items()
        ),
        key=lambda r: risk_sort_key(
            r.risk_level, r.days_until_stockout, r.facility.code, r.medicine.code
        ),
    )
    warnings: list[DomainWarning] = [w for _, f in forecasts.values() for w in f.warnings]
    expiry: list[ExpiryRiskRow] = []
    if scope:
        expiry, expiry_warnings = expiry_rows(
            session, as_of, policy, facilities, medicines, facility_ids=scope
        )
        warnings.extend(expiry_warnings)

    def transfers(status: TransferStatus) -> int:
        stmt = (
            select(func.count())
            .select_from(TransferProposal)
            .where(
                TransferProposal.status == status.value,
                or_(
                    TransferProposal.donor_facility_id.in_(scope),
                    TransferProposal.recipient_facility_id.in_(scope),
                ),
            )
        )
        return int(session.scalar(stmt) or 0)

    pending_procurement = session.scalar(
        select(func.count())
        .select_from(ProcurementProposal)
        .where(
            ProcurementProposal.status == ProcurementStatus.PROPOSED.value,
            ProcurementProposal.facility_id.in_(scope),
        )
    )
    pending_transfer_count = transfers(TransferStatus.PROPOSED)
    pending_procurement_count = int(pending_procurement or 0)
    # D-058 window KPIs: [window_start, as_of]; same scope as every other KPI.
    window_start = as_of - timedelta(days=window_days - 1)
    review_cutoff = datetime.combine(window_start, time.min, tzinfo=UTC)
    approved_in_window = session.scalar(
        select(func.count())
        .select_from(TransferProposal)
        .where(
            TransferProposal.status.in_([s.value for s in COMPLETED_TRANSFER_STATUSES]),
            TransferProposal.reviewed_at >= review_cutoff,
            or_(
                TransferProposal.donor_facility_id.in_(scope),
                TransferProposal.recipient_facility_id.in_(scope),
            ),
        )
    )
    anomalies_in_window = sum(
        1
        for inputs, _ in forecasts.values()
        for point in detect_anomalies(inputs.consumption, as_of).points
        if point.day >= window_start
    )
    procurement_actions = 0
    if scope:
        actions, _ = procurement_rows(
            session,
            as_of,
            policy,
            facilities,
            medicines,
            facility_ids=scope,
            recommendation_status=ProcurementRecommendationStatus.ORDER_RECOMMENDED,
        )
        procurement_actions = len(actions)
    medicines_tracked = session.scalar(
        select(func.count()).select_from(Medicine).where(Medicine.is_active.is_(True))
    )
    recent = session.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(RECENT_N)
    )
    return DashboardSummary(
        meta=analytics_meta(as_of, AlgorithmVersion.FORECAST, policy, warnings=warnings),
        kpis=DashboardKpis(
            facilities_monitored=len(scope),
            medicines_tracked=int(medicines_tracked or 0),
            stockout_risk_counts=risk_counts(r.risk_level for r in rows),
            expiry_at_risk_batches=sum(1 for e in expiry if e.risk_level in AT_RISK),
            pending_transfer_approvals=pending_transfer_count,
            pending_procurement_approvals=pending_procurement_count,
            pending_approvals=pending_transfer_count + pending_procurement_count,
            transfers_in_transit=transfers(TransferStatus.DISPATCHED_SIMULATED),
            window_days=window_days,
            approved_transfers_in_window=int(approved_in_window or 0),
            demand_anomalies_in_window=anomalies_in_window,
            procurement_actions=procurement_actions,
        ),
        critical_items=rows[:TOP_N],
        facility_health=[
            FacilityHealth(
                facility=facilities[fid],
                risk_counts=risk_counts(r.risk_level for r in rows if r.facility.id == fid),
            )
            for fid in scope
        ],
        upcoming_expiry=expiry[:TOP_N],
        recent_activity=[audit_entry(a) for a in recent],
    )
