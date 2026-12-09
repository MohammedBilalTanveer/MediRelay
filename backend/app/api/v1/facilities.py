"""Facilities (API_CONTRACT §3.4). Authenticated, scoped read-only operational data (D-070)."""

from __future__ import annotations

import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import InstrumentedAttribute

from app.algorithms.enums import AlgorithmVersion, FacilityStatus, FacilityType
from app.algorithms.inventory import is_usable
from app.algorithms.types import DomainWarning
from app.api.deps import (
    ApiAccess,
    ClockDep,
    DbSession,
    PolicyDep,
    accessible_facility_ids,
    ensure_facility_access,
    require_permission,
)
from app.api.pagination import PageDep, count_rows
from app.core.errors import NotFoundError
from app.models import Facility, InventoryBatch, Medicine, TransferProposal
from app.repositories.analytics_inputs import OPEN_TRANSFER_STATUSES
from app.schemas.inventory import (
    FacilityDetail,
    FacilityInventoryItem,
    FacilityInventorySummary,
    FacilitySummary,
)
from app.schemas.refs import Page, RiskCounts
from app.services.forecasting import analytics_meta, forecast_pairs, risk_counts_by_facility
from app.services.refs import facility_ref, medicine_ref

router = APIRouter(
    prefix="/facilities",
    tags=["facilities"],
    dependencies=[require_permission("facility.read")],
)

_OPEN = [s.value for s in OPEN_TRANSFER_STATUSES]


def _summary(f: Facility, counts: RiskCounts | None) -> FacilitySummary:
    ref = facility_ref(f)
    return FacilitySummary(
        **ref.model_dump(),
        region=f.region,
        priority_tier=f.priority_tier,
        has_cold_chain_storage=f.has_cold_chain_storage,
        latitude=float(f.latitude),
        longitude=float(f.longitude),
        risk_counts=counts,
    )


def _load(
    session: DbSession,
    facility_id: uuid.UUID,
    allowed_facility_ids: frozenset[uuid.UUID] | None,
) -> Facility:
    facility = session.get(Facility, facility_id)
    if facility is None:
        raise NotFoundError("Facility not found.")
    ensure_facility_access(facility_id, allowed_facility_ids)
    return facility


@router.get("", response_model=Page[FacilitySummary])
def list_facilities(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    paging: PageDep,
    access: ApiAccess,
    search: Annotated[str | None, Query(max_length=100)] = None,
    facility_type: FacilityType | None = None,
    status: FacilityStatus | None = None,
    region: Annotated[str | None, Query(max_length=80)] = None,
) -> Page[FacilitySummary]:
    stmt = select(Facility).order_by(Facility.code)
    allowed_facility_ids = accessible_facility_ids(session, access)
    if allowed_facility_ids is not None:
        stmt = stmt.where(Facility.id.in_(allowed_facility_ids))
    if search:
        stmt = stmt.where(
            or_(
                Facility.name.icontains(search, autoescape=True),
                Facility.code.icontains(search, autoescape=True),
            )
        )
    if facility_type is not None:
        stmt = stmt.where(Facility.facility_type == facility_type.value)
    if status is not None:
        stmt = stmt.where(Facility.status == status.value)
    if region:
        stmt = stmt.where(Facility.region == region)

    total = count_rows(session, stmt)
    facilities = list(session.scalars(stmt.offset(paging.offset).limit(paging.page_size)))
    counts = (
        risk_counts_by_facility(
            forecast_pairs(session, clock.today(), policy, facility_ids=[f.id for f in facilities])
        )
        if facilities
        else {}
    )
    return Page[FacilitySummary](
        items=[_summary(f, counts.get(f.id)) for f in facilities],
        total=total,
        page=paging.page,
        page_size=paging.page_size,
    )


@router.get("/{facility_id}", response_model=FacilityDetail)
def get_facility(
    facility_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> FacilityDetail:
    facility = _load(
        session,
        facility_id,
        accessible_facility_ids(session, access),
    )
    counts = risk_counts_by_facility(
        forecast_pairs(session, clock.today(), policy, facility_ids=[facility.id])
    )

    def open_count(column: InstrumentedAttribute[uuid.UUID]) -> int:
        value = session.scalar(
            select(func.count())
            .select_from(TransferProposal)
            .where(column == facility.id, TransferProposal.status.in_(_OPEN))
        )
        return int(value or 0)

    batch_count = session.scalar(
        select(func.count())
        .select_from(InventoryBatch)
        .where(InventoryBatch.facility_id == facility.id, InventoryBatch.on_hand_quantity > 0)
    )
    return FacilityDetail(
        **_summary(facility, counts.get(facility.id)).model_dump(),
        open_transfers_in=open_count(TransferProposal.recipient_facility_id),
        open_transfers_out=open_count(TransferProposal.donor_facility_id),
        batch_count=int(batch_count or 0),
    )


@router.get("/{facility_id}/inventory-summary", response_model=FacilityInventorySummary)
def inventory_summary(
    facility_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
) -> FacilityInventorySummary:
    """Per-medicine Q1-Q5 quantities and stockout risk. Units are never summed across medicines."""
    facility = _load(
        session,
        facility_id,
        accessible_facility_ids(session, access),
    )
    as_of = clock.today()
    forecasts = forecast_pairs(session, as_of, policy, facility_ids=[facility.id])
    medicines = {
        m.id: m
        for m in session.scalars(
            select(Medicine).where(Medicine.id.in_([key[1] for key in forecasts]))
        )
    }

    items: list[FacilityInventoryItem] = []
    warnings: list[DomainWarning] = []
    for (_, medicine_id), (pair, forecast) in forecasts.items():
        q = forecast.quantities
        usable_expiries = [
            b.expires_on
            for b in pair.batches
            if b.expires_on is not None and b.available > 0 and is_usable(b, as_of)
        ]
        cover = forecast.days_of_cover
        items.append(
            FacilityInventoryItem(
                medicine=medicine_ref(medicines[medicine_id]),
                on_hand_total=q.on_hand_total,
                usable_quantity=q.usable_quantity,
                reserved_quantity=q.reserved_quantity,
                usable_available_quantity=q.usable_available_quantity,
                blocked_quantity=q.blocked_quantity,
                expired_quantity=q.expired_quantity,
                batch_count=sum(1 for b in pair.batches if b.on_hand > 0),
                nearest_expiry=min(usable_expiries, default=None),
                days_of_cover=(
                    float(cover.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
                    if cover is not None
                    else None
                ),
                risk_level=forecast.risk_level,
            )
        )
        warnings.extend(forecast.warnings)
    items.sort(key=lambda item: item.medicine.code)
    return FacilityInventorySummary(
        meta=analytics_meta(as_of, AlgorithmVersion.FORECAST, policy, warnings=warnings),
        facility=facility_ref(facility),
        items=items,
    )
