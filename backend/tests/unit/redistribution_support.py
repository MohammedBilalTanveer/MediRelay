"""Builders shared by the redistribution tests.

Common setup: as_of = D = 2026-12-07, Policy() defaults (receiving buffer 7, dispatch handling 1,
safety buffer 7). Every pair has 90 observed days of constant demand so adjusted_adc == the rate.
Donor lead time is 10 days (supplier option) unless stated, so donor window W = 10 + 7 = 17 and
protected = rate * 17. A route of 1 transit day gives arrival A = D + 1 + 1 = D + 2.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    FacilityStatus,
    ReasonCode,
    RouteStatus,
    StorageRequirement,
)
from app.algorithms.redistribution import (
    DonorCandidate,
    DonorInput,
    FacilityInfo,
    MedicineInfo,
    PairData,
    RedistributionResult,
    RouteInfo,
    find_redistribution_options,
)
from app.algorithms.types import BatchState, ConsumptionRecord, InboundEvent, Policy, SupplierOption

D = date(2026, 12, 7)
R = ReasonCode
POLICY = Policy()
MED = MedicineInfo("med-1", StorageRequirement.ROOM_TEMPERATURE)
COLD = MedicineInfo("med-1", StorageRequirement.COLD_CHAIN)


def day(n: int) -> date:
    return D + timedelta(days=n)


def demand(rate: int, days: int = 90) -> tuple[ConsumptionRecord, ...]:
    return tuple(
        ConsumptionRecord(day(-o), rate, ConsumptionDataStatus.OBSERVED) for o in range(1, days + 1)
    )


def option(lead: int = 10) -> tuple[SupplierOption, ...]:
    return (SupplierOption("sup-1", "SUP-A", True, lead, day(-365)),)


def batch(
    bid: str,
    units: int,
    exp: int,
    *,
    reserved: int = 0,
    status: BatchStatus = BatchStatus.AVAILABLE,
) -> BatchState:
    return BatchState(bid, f"N-{bid}", day(exp), units, reserved, status)


def pair(
    batches: list[BatchState],
    rate: int | None,
    *,
    inbound: list[InboundEvent] | None = None,
    lead: int = 10,
) -> PairData:
    return PairData(
        batches=tuple(batches),
        consumption=demand(rate) if rate is not None else (),
        inbound=tuple(inbound or ()),
        supplier_options=option(lead),
    )


def fac(code: str, *, status: FacilityStatus = FacilityStatus.ACTIVE, cold: bool = True):
    return FacilityInfo(f"fac-{code}", code, status, cold)


def route(transit: int = 1, *, cold: bool = True, status: RouteStatus = RouteStatus.AVAILABLE):
    return RouteInfo(f"route-{transit}", transit, cold, status)


RECIPIENT = fac("REC")


def donor(
    code: str,
    batches: list[BatchState],
    rate: int | None = 1,
    *,
    transit: int | None = 1,
    status: FacilityStatus = FacilityStatus.ACTIVE,
    cold_route: bool = True,
    route_status: RouteStatus = RouteStatus.AVAILABLE,
    lead: int = 10,
) -> DonorInput:
    return DonorInput(
        fac(code, status=status),
        None if transit is None else route(transit, cold=cold_route, status=route_status),
        pair(batches, rate, lead=lead),
    )


def run(
    donors: list[DonorInput],
    *,
    recipient_batches: list[BatchState] | None = None,
    recipient_rate: int | None = 10,
    recipient_inbound: list[InboundEvent] | None = None,
    medicine: MedicineInfo = MED,
    recipient: FacilityInfo = RECIPIENT,
    horizon: int | None = 30,
) -> RedistributionResult:
    return find_redistribution_options(
        as_of=D,
        recipient=recipient,
        recipient_data=pair(recipient_batches or [], recipient_rate, inbound=recipient_inbound),
        medicine=medicine,
        donors=donors,
        policy=POLICY,
        horizon_days=horizon,
    )


def only(result: RedistributionResult) -> DonorCandidate:
    assert len(result.candidates) == 1
    return result.candidates[0]
