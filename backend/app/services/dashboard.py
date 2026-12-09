"""Application orchestration for the network dashboard summary."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, or_, select, union
from sqlalchemy.orm import Session

from app.algorithms.anomaly import detect_anomalies
from app.algorithms.enums import (
    AlgorithmVersion,
    ExpiryRiskLevel,
    ProcurementRecommendationStatus,
    ProcurementStatus,
    TransferStatus,
)
from app.algorithms.forecasting import risk_sort_key
from app.algorithms.types import DomainWarning, Policy
from app.core.errors import NotFoundError
from app.models import (
    AuditLog,
    Facility,
    InventoryBatch,
    Medicine,
    ProcurementProposal,
    TransferProposal,
)
from app.repositories.analytics_inputs import load_pair_inputs
from app.schemas.dashboard import (
    DashboardKpis,
    DashboardSummary,
    ExpiryRiskRow,
    FacilityHealth,
)
from app.services import stockout
from app.services.audit import audit_entry
from app.services.expiry import expiry_rows_from_inputs
from app.services.forecasting import analytics_meta, forecast_pairs_from_inputs, risk_counts
from app.services.insights import COMPLETED_TRANSFER_STATUSES
from app.services.procurement import procurement_rows_from_inputs
from app.services.refs import load_refs

TOP_N = 10
RECENT_N = 5
AT_RISK = (ExpiryRiskLevel.HIGH, ExpiryRiskLevel.MEDIUM)


def build_dashboard_summary(
    session: Session,
    as_of: date,
    policy: Policy,
    facility_id: uuid.UUID | None = None,
    region: str | None = None,
    window_days: int = 30,
    facility_ids: Collection[uuid.UUID] | None = None,
) -> DashboardSummary:
    facilities, medicines = load_refs(session)
    facility_stmt = select(Facility.id).order_by(Facility.code)
    if facility_id is not None:
        if facility_id not in facilities:
            raise NotFoundError("Facility not found.")
        facility_stmt = facility_stmt.where(Facility.id == facility_id)
    if facility_ids is not None:
        facility_stmt = facility_stmt.where(Facility.id.in_(facility_ids))
    if region:
        facility_stmt = facility_stmt.where(Facility.region == region)
    scope = list(session.scalars(facility_stmt))

    pair_inputs = load_pair_inputs(session, as_of, facility_ids=scope) if scope else {}
    forecasts = forecast_pairs_from_inputs(pair_inputs, as_of, policy)
    rows = sorted(
        (
            stockout.risk_row(forecast, facilities[fid], medicines[mid])
            for (fid, mid), (_, forecast) in forecasts.items()
        ),
        key=lambda row: risk_sort_key(
            row.risk_level, row.days_until_stockout, row.facility.code, row.medicine.code
        ),
    )
    warnings: list[DomainWarning] = [
        warning for _, forecast in forecasts.values() for warning in forecast.warnings
    ]
    expiry: list[ExpiryRiskRow] = []
    if scope:
        expiry, expiry_warnings = expiry_rows_from_inputs(
            pair_inputs, as_of, policy, facilities, medicines
        )
        warnings.extend(expiry_warnings)

    def transfer_count(status: TransferStatus) -> int:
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
    pending_transfer_count = transfer_count(TransferStatus.PROPOSED)
    pending_procurement_count = int(pending_procurement or 0)
    window_start = as_of - timedelta(days=window_days - 1)
    review_cutoff = datetime.combine(window_start, time.min, tzinfo=UTC)
    approved_in_window = session.scalar(
        select(func.count())
        .select_from(TransferProposal)
        .where(
            TransferProposal.status.in_([status.value for status in COMPLETED_TRANSFER_STATUSES]),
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
        stockout_forecasts = {key: forecast for key, (_, forecast) in forecasts.items()}
        actions, _ = procurement_rows_from_inputs(
            pair_inputs,
            session,
            as_of,
            policy,
            facilities,
            medicines,
            recommendation_status=ProcurementRecommendationStatus.ORDER_RECOMMENDED,
            stockout_forecasts=stockout_forecasts,
        )
        procurement_actions = len(actions)
    medicines_tracked = session.scalar(
        select(func.count()).select_from(Medicine).where(Medicine.is_active.is_(True))
    )
    recent_stmt = select(AuditLog)
    if facility_ids is not None:
        related_entities = union(
            select(TransferProposal.id).where(
                or_(
                    TransferProposal.donor_facility_id.in_(scope),
                    TransferProposal.recipient_facility_id.in_(scope),
                )
            ),
            select(ProcurementProposal.id).where(ProcurementProposal.facility_id.in_(scope)),
            select(InventoryBatch.id).where(InventoryBatch.facility_id.in_(scope)),
        )
        recent_stmt = recent_stmt.where(AuditLog.entity_id.in_(related_entities))
    recent = session.scalars(
        recent_stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(RECENT_N)
    )
    return DashboardSummary(
        meta=analytics_meta(as_of, AlgorithmVersion.FORECAST, policy, warnings=warnings),
        kpis=DashboardKpis(
            facilities_monitored=len(scope),
            medicines_tracked=int(medicines_tracked or 0),
            stockout_risk_counts=risk_counts(row.risk_level for row in rows),
            expiry_at_risk_batches=sum(1 for row in expiry if row.risk_level in AT_RISK),
            pending_transfer_approvals=pending_transfer_count,
            pending_procurement_approvals=pending_procurement_count,
            pending_approvals=pending_transfer_count + pending_procurement_count,
            transfers_in_transit=transfer_count(TransferStatus.DISPATCHED_SIMULATED),
            window_days=window_days,
            approved_transfers_in_window=int(approved_in_window or 0),
            demand_anomalies_in_window=anomalies_in_window,
            procurement_actions=procurement_actions,
        ),
        critical_items=rows[:TOP_N],
        facility_health=[
            FacilityHealth(
                facility=facilities[facility_id],
                risk_counts=risk_counts(
                    row.risk_level for row in rows if row.facility.id == facility_id
                ),
            )
            for facility_id in scope
        ],
        upcoming_expiry=expiry[:TOP_N],
        recent_activity=[audit_entry(entry) for entry in recent],
    )
