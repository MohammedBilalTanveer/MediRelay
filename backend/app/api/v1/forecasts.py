"""Stockout forecasts (API_CONTRACT §3.7). All numbers come from the pure S1-S6 engine."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.algorithms.enums import AlgorithmVersion, DataQualityStatus, StockoutRiskLevel
from app.algorithms.forecasting import forecast_stockout, risk_sort_key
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
from app.api.pagination import PageDep
from app.core.errors import NotFoundError
from app.models import Facility, Medicine
from app.repositories.analytics_inputs import load_pair_inputs
from app.schemas.forecast import StockoutForecastDetail, StockoutRiskPage, StockoutRiskRow
from app.schemas.insights import BacktestReport
from app.services import stockout
from app.services.forecasting import analytics_meta, forecast_pairs
from app.services.insights import backtest_report
from app.services.refs import facility_ref, load_refs, medicine_ref

router = APIRouter(
    prefix="/forecasts",
    tags=["forecasts"],
    dependencies=[require_permission("forecast.read")],
)

Horizon = Annotated[int | None, Query(ge=7, le=180)]


@router.get("/stockout", response_model=StockoutRiskPage)
def list_stockout_risks(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    paging: PageDep,
    access: ApiAccess,
    facility_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
    risk_level: StockoutRiskLevel | None = None,
    data_quality_status: DataQualityStatus | None = None,
    horizon_days: Horizon = None,
) -> StockoutRiskPage:
    """Every (facility, medicine) pair in scope, S6 order (critical first, soonest first)."""
    allowed_facility_ids = accessible_facility_ids(session, access)
    if facility_id is not None:
        ensure_facility_access(facility_id, allowed_facility_ids)
    facility_ids = (
        [facility_id]
        if facility_id is not None
        else list(allowed_facility_ids)
        if allowed_facility_ids is not None
        else None
    )
    as_of = clock.today()
    forecasts = forecast_pairs(
        session,
        as_of,
        policy,
        facility_ids=facility_ids,
        medicine_ids=[medicine_id] if medicine_id is not None else None,
        horizon_days=horizon_days,
    )
    facilities = {f.id: facility_ref(f) for f in session.scalars(select(Facility))}
    medicines = {m.id: medicine_ref(m) for m in session.scalars(select(Medicine))}

    rows: list[StockoutRiskRow] = []
    warnings: list[DomainWarning] = []
    for (fid, mid), (_, forecast) in forecasts.items():
        if risk_level is not None and forecast.risk_level is not risk_level:
            continue
        if (
            data_quality_status is not None
            and forecast.demand.data_quality_status is not data_quality_status
        ):
            continue
        rows.append(stockout.risk_row(forecast, facilities[fid], medicines[mid]))
        warnings.extend(forecast.warnings)
    rows.sort(
        key=lambda r: risk_sort_key(
            r.risk_level, r.days_until_stockout, r.facility.code, r.medicine.code
        )
    )
    page = rows[paging.offset : paging.offset + paging.page_size]
    return StockoutRiskPage(
        items=page,
        total=len(rows),
        page=paging.page,
        page_size=paging.page_size,
        meta=analytics_meta(as_of, AlgorithmVersion.FORECAST, policy, warnings=warnings),
    )


@router.get("/stockout/{facility_id}/{medicine_id}", response_model=StockoutForecastDetail)
def get_stockout_forecast(
    facility_id: uuid.UUID,
    medicine_id: uuid.UUID,
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    access: ApiAccess,
    horizon_days: Horizon = None,
) -> StockoutForecastDetail:
    facility = session.get(Facility, facility_id)
    medicine = session.get(Medicine, medicine_id)
    if facility is None or medicine is None:
        raise NotFoundError("Facility or medicine not found.")
    ensure_facility_access(
        facility_id,
        accessible_facility_ids(session, access),
    )

    as_of = clock.today()
    pair = load_pair_inputs(session, as_of, facility_ids=[facility.id], medicine_ids=[medicine.id])
    inputs = pair.get((facility.id, medicine.id))
    forecast = forecast_stockout(
        as_of=as_of,
        batches=inputs.batches if inputs else (),
        consumption=inputs.consumption if inputs else (),
        inbound=inputs.inbound if inputs else (),
        supplier_options=inputs.supplier_options if inputs else (),
        policy=policy,
        horizon_days=horizon_days,
    )
    f_ref, m_ref = facility_ref(facility), medicine_ref(medicine)
    return StockoutForecastDetail(
        meta=analytics_meta(
            as_of,
            AlgorithmVersion.FORECAST,
            policy,
            warnings=forecast.warnings,
            reason_codes=forecast.reason_codes,
        ),
        facility=f_ref,
        medicine=m_ref,
        quantities=stockout.quantities(forecast),
        demand=stockout.demand(forecast, policy),
        history=stockout.history(inputs.consumption if inputs else (), as_of),
        projection=stockout.projection(forecast),
        inbound=stockout.inbound(forecast),
        days_of_cover=stockout.dp2_opt(forecast.days_of_cover),
        projected_stockout_date=forecast.projected_stockout_date,
        days_until_stockout=forecast.days_until_stockout,
        reorder_point=forecast.reorder_point,
        lead_time_days=forecast.lead_time_days,
        lead_time_known=forecast.lead_time_known,
        safety_buffer_days=forecast.safety_buffer_days,
        horizon_days=forecast.horizon_days,
        effective_horizon_days=forecast.effective_horizon_days,
        risk_level=forecast.risk_level,
        data_quality_status=forecast.demand.data_quality_status,
        explanation=stockout.explanation(forecast, f_ref, m_ref),
    )


@router.get("/backtest", response_model=BacktestReport)
def get_backtest(
    session: DbSession,
    clock: ClockDep,
    policy: PolicyDep,
    paging: PageDep,
    access: ApiAccess,
    facility_id: uuid.UUID | None = None,
    medicine_id: uuid.UUID | None = None,
) -> BacktestReport:
    """Rolling-origin MAE/WAPE of the demand baseline (API_CONTRACT §3.9a, BT1-BT4)."""
    allowed_facility_ids = accessible_facility_ids(session, access)
    if facility_id is not None:
        ensure_facility_access(facility_id, allowed_facility_ids)
    facilities, medicines = load_refs(session)
    return backtest_report(
        session,
        clock.today(),
        policy,
        facilities,
        medicines,
        paging,
        facility_ids=(
            [facility_id]
            if facility_id
            else list(allowed_facility_ids)
            if allowed_facility_ids is not None
            else None
        ),
        medicine_ids=[medicine_id] if medicine_id else None,
    )
