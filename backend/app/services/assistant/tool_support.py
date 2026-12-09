"""Shared assistant evidence, link, entity-validation, and response helpers."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.algorithms.forecasting import risk_sort_key
from app.models import Facility, Medicine
from app.schemas.assistant import AssistantEvidence, AssistantLink
from app.schemas.forecast import StockoutRiskRow
from app.schemas.procurement import ProcurementRecommendationOut
from app.schemas.refs import FacilityRef, MedicineRef
from app.services import stockout
from app.services.assistant.types import MAX_EVIDENCE_ITEMS, ToolContext, ToolError
from app.services.forecasting import forecast_pairs


def date_string(value: date | None) -> str | None:
    return value.isoformat() if value else None


def medicine_label(medicine: MedicineRef) -> str:
    """Name plus strength, without repeating a strength the catalogue name already has."""
    if medicine.strength and medicine.strength.lower() not in medicine.name.lower():
        return f"{medicine.name} {medicine.strength}"
    return medicine.name


def evidence(
    label: str,
    value: str | int | float | None,
    entity_type: str,
    entity_id: uuid.UUID | None,
    as_of: date,
) -> AssistantEvidence:
    return AssistantEvidence(
        label=label, value=value, entity_type=entity_type, entity_id=entity_id, as_of=as_of
    )


def link(label: str, path: str) -> AssistantLink:
    return AssistantLink(label=label, path=path)


def require_facility(
    session: Session,
    facility_id: uuid.UUID | None,
    facility_ids: frozenset[uuid.UUID] | None = None,
) -> None:
    if facility_id is None:
        return
    if facility_ids is not None and facility_id not in facility_ids:
        raise ToolError("Facility not found.")
    if session.get(Facility, facility_id) is None:
        raise ToolError("Facility not found.")


def require_medicine(session: Session, medicine_id: uuid.UUID | None) -> None:
    if medicine_id is not None and session.get(Medicine, medicine_id) is None:
        raise ToolError(f"Medicine {medicine_id} was not found.")


def risk_item(row: StockoutRiskRow) -> dict[str, Any]:
    return {
        "facility": row.facility.name,
        "facility_code": row.facility.code,
        "facility_id": str(row.facility.id),
        "medicine": medicine_label(row.medicine),
        "medicine_id": str(row.medicine.id),
        "unit": row.medicine.base_unit,
        "usable_available_quantity": row.usable_available_quantity,
        "adjusted_adc": row.adjusted_adc,
        "days_of_cover": row.days_of_cover,
        "projected_stockout_date": date_string(row.projected_stockout_date),
        "days_until_stockout": row.days_until_stockout,
        "lead_time_days": row.lead_time_days,
        "risk_level": row.risk_level.value,
        "data_quality_status": row.data_quality_status.value,
    }


def risk_rows(
    ctx: ToolContext,
    facility_id: uuid.UUID | None,
    medicine_id: uuid.UUID | None,
    refs: tuple[dict[uuid.UUID, FacilityRef], dict[uuid.UUID, MedicineRef]],
) -> list[StockoutRiskRow]:
    facilities, medicines = refs
    forecasts = forecast_pairs(
        ctx.session,
        ctx.as_of,
        ctx.policy,
        facility_ids=(
            [facility_id]
            if facility_id is not None
            else list(ctx.facility_ids)
            if ctx.facility_ids is not None
            else None
        ),
        medicine_ids=[medicine_id] if medicine_id else None,
    )
    rows = [
        stockout.risk_row(forecast, facilities[facility_id], medicines[medicine_id])
        for (facility_id, medicine_id), (_, forecast) in forecasts.items()
    ]
    rows.sort(
        key=lambda row: risk_sort_key(
            row.risk_level, row.days_until_stockout, row.facility.code, row.medicine.code
        )
    )
    return rows


def risk_evidence(items: list[StockoutRiskRow], as_of: date) -> list[AssistantEvidence]:
    output: list[AssistantEvidence] = []
    for row in items[:MAX_EVIDENCE_ITEMS]:
        where = f"{row.medicine.name} at {row.facility.name}"
        output.append(
            evidence(
                f"Usable available ({row.medicine.base_unit}): {where}",
                row.usable_available_quantity,
                "inventory_pair",
                row.facility.id,
                as_of,
            )
        )
        output.append(
            evidence(
                f"Risk level: {where}",
                row.risk_level.value,
                "stockout_forecast",
                row.facility.id,
                as_of,
            )
        )
        if row.days_until_stockout is not None:
            output.append(
                evidence(
                    f"Days until stockout: {where}",
                    row.days_until_stockout,
                    "stockout_forecast",
                    row.facility.id,
                    as_of,
                )
            )
    return output


def forecast_links(items: list[StockoutRiskRow]) -> list[AssistantLink]:
    return [
        link(
            f"Forecast: {row.medicine.name} at {row.facility.name}",
            f"/forecasts/{row.facility.id}/{row.medicine.id}",
        )
        for row in items[:MAX_EVIDENCE_ITEMS]
    ]


def procurement_item(row: ProcurementRecommendationOut) -> dict[str, Any]:
    return {
        "facility": row.facility.name,
        "facility_id": str(row.facility.id),
        "medicine": medicine_label(row.medicine),
        "medicine_id": str(row.medicine.id),
        "unit": row.medicine.base_unit,
        "recommendation_status": row.recommendation_status.value,
        "usable_available_quantity": row.usable_available_quantity,
        "net_requirement": row.net_requirement,
        "suggested_order_quantity": row.suggested_order_quantity,
        "supplier": row.supplier.name if row.supplier else None,
        "lead_time_days": row.lead_time_days,
        "estimated_arrival_date": date_string(row.estimated_arrival_date),
        "projected_stockout_date": date_string(row.projected_stockout_date),
        "stockout_before_supplier_arrival": row.stockout_before_supplier_arrival,
        "reason_codes": row.reason_codes,
    }
