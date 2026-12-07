"""Network overview (API_CONTRACT §3.3).

Reports counts per risk class only; units are never summed across medicines (C8).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select

from app.algorithms.enums import (
    ActorType,
    AlgorithmVersion,
    ExpiryRiskLevel,
    ProcurementStatus,
    TransferStatus,
)
from app.algorithms.forecasting import risk_sort_key
from app.algorithms.types import DomainWarning
from app.api.deps import ClockDep, DbSession, PolicyDep
from app.core.errors import NotFoundError
from app.models import AuditLog, Facility, Medicine, ProcurementProposal, TransferProposal
from app.schemas.dashboard import (
    AuditLogEntry,
    DashboardKpis,
    DashboardSummary,
    ExpiryRiskRow,
    FacilityHealth,
)
from app.services import stockout
from app.services.expiry import expiry_rows
from app.services.forecasting import analytics_meta, forecast_pairs, risk_counts
from app.services.refs import load_refs

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

TOP_N = 10
RECENT_N = 5
AT_RISK = (ExpiryRiskLevel.HIGH, ExpiryRiskLevel.MEDIUM)


def audit_entry(row: AuditLog) -> AuditLogEntry:
    return AuditLogEntry(
        id=row.id,
        actor_type=ActorType(row.actor_type),
        actor_label=row.actor_label,
        action=row.action,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        before_state=row.before_state,
        after_state=row.after_state,
        reason=row.reason,
        created_at=row.created_at,
    )


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    facility_id: uuid.UUID | None = None,
    region: Annotated[str | None, Query(max_length=80)] = None,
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
            pending_transfer_approvals=transfers(TransferStatus.PROPOSED),
            pending_procurement_approvals=int(pending_procurement or 0),
            transfers_in_transit=transfers(TransferStatus.DISPATCHED_SIMULATED),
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
