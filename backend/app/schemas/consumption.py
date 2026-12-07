"""Consumption trend (API_CONTRACT §3.3a, D-058)."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from pydantic import AfterValidator

from app.schemas.common import ApiModel
from app.schemas.refs import AnalyticsMeta, MedicineRef


class ConsumptionPoint(ApiModel):
    date: date
    quantity: int | None
    facilities_reported: int
    facilities_missing: int


class ConsumptionTrend(ApiModel):
    meta: AnalyticsMeta
    medicine: MedicineRef
    unit: str
    window_days: int
    start_date: date
    end_date: date
    facilities_in_scope: int
    points: list[ConsumptionPoint]
    total_reported_quantity: int
    average_daily_quantity: float | None


def _check_window(value: int) -> int:
    if value not in (7, 30, 90):
        raise ValueError("Input should be 7, 30 or 90")
    return value


# Query-string safe (a Literal[int] rejects the string "7"); anything else is a normal 422.
WindowDays = Annotated[int, AfterValidator(_check_window)]
