"""Procurement recommendations across pairs (PR1-PR10): repository inputs -> pure engine."""

from __future__ import annotations

import uuid
from collections.abc import Collection, Mapping
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import ProcurementRecommendationStatus
from app.algorithms.forecasting import select_supplier_option
from app.algorithms.procurement import (
    ProcurementRecommendation,
    recommend_procurement,
    recommend_procurement_from_forecast,
)
from app.algorithms.types import DomainWarning, Policy, StockoutForecast
from app.models import Supplier
from app.repositories.analytics_inputs import PairInputs, PairKey, load_pair_inputs
from app.schemas.procurement import ProcurementRecommendationOut, SupplierRef
from app.schemas.refs import FacilityRef, MedicineRef, WarningItem
from app.services.stockout import dp2_opt

_STATUS_RANK = {
    ProcurementRecommendationStatus.ORDER_RECOMMENDED: 0,
    ProcurementRecommendationStatus.NOT_COMPUTABLE: 1,
    ProcurementRecommendationStatus.NO_ORDER_NEEDED: 2,
}


def recommendation_out(
    result: ProcurementRecommendation,
    facility: FacilityRef,
    medicine: MedicineRef,
    suppliers: dict[str, tuple[str, str]],
) -> ProcurementRecommendationOut:
    supplier = None
    if result.supplier is not None:
        code, name = suppliers.get(result.supplier.supplier_id, (result.supplier.supplier_code, ""))
        supplier = SupplierRef(id=uuid.UUID(result.supplier.supplier_id), code=code, name=name)
    return ProcurementRecommendationOut(
        facility=facility,
        medicine=medicine,
        recommendation_status=result.recommendation_status,
        lead_time_days=result.lead_time_days,
        lead_time_known=result.lead_time_known,
        review_period_days=result.review_period_days,
        planning_horizon_days=result.planning_horizon_days,
        adjusted_adc=dp2_opt(result.adjusted_adc),
        forecast_demand=result.forecast_demand,
        safety_stock=result.safety_stock,
        target_stock=result.target_stock,
        usable_available_quantity=result.usable_available_quantity,
        qualifying_inbound_quantity=result.qualifying_inbound_quantity,
        projected_expiry_loss=result.projected_expiry_loss,
        net_requirement=result.net_requirement,
        conditional_inbound_quantity=result.conditional_inbound_quantity,
        net_requirement_if_conditional_received=result.net_requirement_if_conditional_received,
        supplier=supplier,
        pack_size=result.pack_size,
        minimum_order_quantity=result.minimum_order_quantity,
        suggested_order_quantity=result.suggested_order_quantity,
        estimated_arrival_date=result.estimated_arrival_date,
        projected_stockout_date=result.projected_stockout_date,
        stockout_before_supplier_arrival=result.stockout_before_supplier_arrival,
        reason_codes=[str(c) for c in result.reason_codes],
        warnings=[WarningItem(code=w.code, message=w.message) for w in result.warnings],
    )


def procurement_rows(
    session: Session,
    as_of: date,
    policy: Policy,
    facilities: dict[uuid.UUID, FacilityRef],
    medicines: dict[uuid.UUID, MedicineRef],
    *,
    facility_ids: Collection[uuid.UUID] | None = None,
    medicine_ids: Collection[uuid.UUID] | None = None,
    recommendation_status: ProcurementRecommendationStatus | None = None,
    supplier: str | None = None,
    region: str | None = None,
    search: str | None = None,
    facility_regions: dict[uuid.UUID, str] | None = None,
) -> tuple[list[ProcurementRecommendationOut], list[DomainWarning]]:
    inputs = load_pair_inputs(session, as_of, facility_ids=facility_ids, medicine_ids=medicine_ids)
    return procurement_rows_from_inputs(
        inputs,
        session,
        as_of,
        policy,
        facilities,
        medicines,
        recommendation_status=recommendation_status,
        supplier=supplier,
        region=region,
        search=search,
        facility_regions=facility_regions,
    )


def procurement_rows_from_inputs(
    inputs: dict[PairKey, PairInputs],
    session: Session,
    as_of: date,
    policy: Policy,
    facilities: dict[uuid.UUID, FacilityRef],
    medicines: dict[uuid.UUID, MedicineRef],
    *,
    recommendation_status: ProcurementRecommendationStatus | None = None,
    supplier: str | None = None,
    region: str | None = None,
    search: str | None = None,
    facility_regions: dict[uuid.UUID, str] | None = None,
    stockout_forecasts: Mapping[PairKey, StockoutForecast] | None = None,
) -> tuple[list[ProcurementRecommendationOut], list[DomainWarning]]:
    """Calculate procurement rows from an already-loaded request-scoped pair mapping."""
    suppliers = {str(s.id): (s.code, s.name) for s in session.scalars(select(Supplier))}
    supplier_key = supplier.strip().casefold() if supplier else ""
    region_key = region.strip().casefold() if region else ""
    search_key = search.strip().casefold() if search else ""
    facility_regions = facility_regions or {}
    rows: list[ProcurementRecommendationOut] = []
    warnings: list[DomainWarning] = []
    for (facility_id, medicine_id), pair in inputs.items():
        facility = facilities[facility_id]
        medicine = medicines[medicine_id]
        facility_region = facility_regions.get(facility_id, "")
        selected_supplier = select_supplier_option(pair.supplier_options, as_of)
        supplier_code, supplier_name = (
            suppliers.get(
                selected_supplier.supplier_id,
                (selected_supplier.supplier_code, ""),
            )
            if selected_supplier
            else ("", "")
        )
        if supplier_key and supplier_key not in f"{supplier_code} {supplier_name}".casefold():
            continue
        if region_key and facility_region.casefold() != region_key:
            continue
        searchable = " ".join(
            (
                facility.code,
                facility.name,
                facility_region,
                medicine.code,
                medicine.name,
                supplier_code,
                supplier_name,
            )
        ).casefold()
        if search_key and search_key not in searchable:
            continue

        if stockout_forecasts is None:
            result = recommend_procurement(
                as_of=as_of,
                batches=pair.batches,
                consumption=pair.consumption,
                inbound=pair.inbound,
                supplier_options=pair.supplier_options,
                policy=policy,
            )
        else:
            result = recommend_procurement_from_forecast(
                as_of=as_of,
                batches=pair.batches,
                inbound=pair.inbound,
                supplier_options=pair.supplier_options,
                policy=policy,
                forecast=stockout_forecasts[(facility_id, medicine_id)],
            )
        if (
            recommendation_status is not None
            and result.recommendation_status is not recommendation_status
        ):
            continue
        warnings.extend(result.warnings)
        rows.append(recommendation_out(result, facility, medicine, suppliers))
    rows.sort(
        key=lambda r: (
            _STATUS_RANK[r.recommendation_status],
            r.projected_stockout_date is None,
            r.projected_stockout_date or date.max,
            r.facility.code,
            r.medicine.code,
        )
    )
    return rows, warnings
