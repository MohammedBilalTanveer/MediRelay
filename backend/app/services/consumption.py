"""Daily consumption trend for ONE medicine (API_CONTRACT §3.3a, D-058).

Window end: the forecasting history is read as `consumption_date < as_of`
(repositories/analytics_inputs.py), so the last history day is `as_of - 1`. The trend window
ends on that same day and covers `window_days` consecutive days. `as_of` comes from the injected
Clock; this module never reads the system date. Quantities are never summed across medicines (C8).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import AlgorithmVersion, ConsumptionDataStatus
from app.algorithms.types import Policy
from app.models import ConsumptionRecord, Facility
from app.schemas.consumption import ConsumptionPoint, ConsumptionTrend
from app.schemas.refs import MedicineRef
from app.services.forecasting import analytics_meta


def consumption_trend(
    session: Session,
    as_of: date,
    policy: Policy,
    medicine: MedicineRef,
    facility_ids: list[uuid.UUID],
    window_days: int,
) -> ConsumptionTrend:
    end = as_of - timedelta(days=1)
    start = end - timedelta(days=window_days - 1)
    reported: dict[date, list[int]] = defaultdict(list)
    if facility_ids:
        stmt = select(ConsumptionRecord).where(
            ConsumptionRecord.medicine_id == medicine.id,
            ConsumptionRecord.facility_id.in_(facility_ids),
            ConsumptionRecord.consumption_date >= start,
            ConsumptionRecord.consumption_date <= end,
            ConsumptionRecord.data_status != ConsumptionDataStatus.MISSING.value,
            ConsumptionRecord.quantity_consumed.is_not(None),
        )
        for rec in session.scalars(stmt):
            if rec.quantity_consumed is None:
                continue
            reported[rec.consumption_date].append(rec.quantity_consumed)
    in_scope = len(facility_ids)
    points = []
    for offset in range(window_days):
        day = start + timedelta(days=offset)
        values = reported.get(day, [])
        points.append(
            ConsumptionPoint(
                date=day,
                quantity=sum(values) if values else None,
                facilities_reported=len(values),
                facilities_missing=in_scope - len(values),
            )
        )
    known = [p.quantity for p in points if p.quantity is not None]
    return ConsumptionTrend(
        meta=analytics_meta(as_of, AlgorithmVersion.CONSUMPTION_TREND, policy),
        medicine=medicine,
        unit=medicine.base_unit,
        window_days=window_days,
        start_date=start,
        end_date=end,
        facilities_in_scope=in_scope,
        points=points,
        total_reported_quantity=sum(known),
        average_daily_quantity=round(sum(known) / len(known), 2) if known else None,
    )


def scoped_facility_ids(
    session: Session, facility_id: uuid.UUID | None, region: str | None
) -> list[uuid.UUID]:
    stmt = select(Facility.id).order_by(Facility.code)
    if facility_id is not None:
        stmt = stmt.where(Facility.id == facility_id)
    if region:
        stmt = stmt.where(Facility.region == region)
    return list(session.scalars(stmt))
