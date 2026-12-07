"""Anomaly, backtest and resource-equity responses (API_CONTRACT §3.9, §3.9a, §3.9b; D-052)."""

from __future__ import annotations

import datetime as dt
from typing import Literal

from app.schemas.common import ApiModel
from app.schemas.refs import AnalyticsMeta, FacilityRef, MedicineRef

BacktestMethod = Literal["weighted_30_7", "adc_30_only", "adc_7_only"]


class AnomalyRow(ApiModel):
    facility: FacilityRef
    medicine: MedicineRef
    date: dt.date
    observed_quantity: int
    baseline_median: float
    mad: float
    robust_z: float
    deviation_abs: float
    deviation_pct: float | None
    window_days: int
    projected_stockout_date: dt.date | None
    projected_stockout_date_without_anomalies: dt.date | None
    reason_codes: list[str]


class AnomalyPage(ApiModel):
    items: list[AnomalyRow]
    total: int
    page: int
    page_size: int
    meta: AnalyticsMeta


class BacktestMethodScore(ApiModel):
    method: BacktestMethod
    mae: float | None
    wape: float | None
    evaluated_points: int


class BacktestPairRow(ApiModel):
    facility: FacilityRef
    medicine: MedicineRef
    mae: float
    wape: float | None
    evaluated_points: int


class BacktestReport(ApiModel):
    meta: AnalyticsMeta
    origins: list[dt.date]
    horizon_days: int
    excluded_pairs: int
    methods: list[BacktestMethodScore]
    pairs: list[BacktestPairRow]
    total: int
    page: int
    page_size: int


class FacilityEquityRow(ApiModel):
    facility: FacilityRef
    region: str
    priority_tier: int
    critical_pairs: int
    high_pairs: int
    share_of_network_critical_high_pct: float
    transfers_received: int
    transfers_sent: int
    inbound_pending: int
    underserved: bool
    reason_codes: list[str]


class EquityReport(ApiModel):
    meta: AnalyticsMeta
    lookback_days: int
    facilities: list[FacilityEquityRow]
