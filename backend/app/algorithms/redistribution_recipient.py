"""Recipient analysis and summary for redistribution (R1-R2)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.algorithms.demand import compute_demand_baseline
from app.algorithms.enums import ReasonCode
from app.algorithms.inventory import (
    classify_inbound,
    inbound_arrivals,
    quantity_breakdown,
    usable_lots,
)
from app.algorithms.projection import project_inventory
from app.algorithms.redistribution_types import (
    FacilityInfo,
    MedicineInfo,
    PairData,
    RecipientSummary,
)
from app.algorithms.redistribution_units import ceil_units
from app.algorithms.types import (
    Arrival,
    DemandBaseline,
    DomainWarning,
    Lot,
    Policy,
    ProjectionResult,
    QuantityBreakdown,
)


@dataclass(frozen=True, slots=True)
class RecipientContext:
    info: FacilityInfo
    medicine: MedicineInfo
    as_of: date
    horizon: int
    policy: Policy
    quantities: QuantityBreakdown
    demand: DemandBaseline
    lots: tuple[Lot, ...]
    arrivals: tuple[Arrival, ...]
    projection: ProjectionResult | None
    gap: int
    blockers: tuple[ReasonCode, ...]
    warnings: tuple[DomainWarning, ...]


def check_horizon(horizon: int) -> None:
    if not 7 <= horizon <= 90:
        raise ValueError("horizon_days must be within 7..90")


def analyse_recipient(
    as_of: date,
    facility: FacilityInfo,
    medicine: MedicineInfo,
    data: PairData,
    horizon: int,
    policy: Policy,
) -> RecipientContext:
    quantities = quantity_breakdown(data.batches, as_of)
    demand = compute_demand_baseline(data.consumption, as_of, policy)
    classified = classify_inbound(data.inbound, as_of)
    arrivals = inbound_arrivals(classified)
    lots = usable_lots(data.batches, as_of)
    adc = demand.adjusted_adc
    warnings: list[DomainWarning] = list(demand.warnings)
    if any(ReasonCode.INBOUND_OVERDUE in check.reason_codes for check in classified):
        warnings.append(
            DomainWarning(
                ReasonCode.INBOUND_OVERDUE,
                "Confirmed inbound past its expected arrival date was not counted (Q12).",
            )
        )
    projection: ProjectionResult | None = None
    gap = 0
    blockers: list[ReasonCode] = []
    if not medicine.presentation_verified or adc is None:
        blockers.append(ReasonCode.DATA_INSUFFICIENT)
    else:
        projection = project_inventory(
            as_of=as_of,
            horizon_days=horizon,
            lots=lots,
            arrivals=arrivals,
            daily_demand=adc,
        )
        gap = ceil_units(projection.total_unmet)
        if gap == 0:
            blockers.append(ReasonCode.NO_RECIPIENT_GAP)
    return RecipientContext(
        info=facility,
        medicine=medicine,
        as_of=as_of,
        horizon=horizon,
        policy=policy,
        quantities=quantities,
        demand=demand,
        lots=lots,
        arrivals=arrivals,
        projection=projection,
        gap=gap,
        blockers=tuple(blockers),
        warnings=tuple(warnings),
    )


def recipient_summary(context: RecipientContext) -> RecipientSummary:
    return RecipientSummary(
        facility=context.info,
        usable_available_quantity=context.quantities.usable_available_quantity,
        adjusted_adc=context.demand.adjusted_adc,
        projected_stockout_date=(context.projection.stockout_date if context.projection else None),
        recipient_gap=context.gap,
        horizon_days=context.horizon,
        data_quality_status=context.demand.data_quality_status,
    )
