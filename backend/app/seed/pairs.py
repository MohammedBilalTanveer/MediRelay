"""Seed facility-medicine pair selection and deterministic demand scale."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from app.seed import catalog, scenarios
from app.seed.plan import SeedContext, pair_key


def _half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def build_pairs(context: SeedContext) -> list[tuple[str, str]]:  # noqa: ARG001 - phase signature
    """Every seeded pair, sorted by facility code then medicine code."""
    result: set[tuple[str, str]] = {
        (pair.facility, pair.medicine) for pair in scenarios.EXPLICIT_PAIRS
    }
    for facility in catalog.FACILITIES:
        for medicine in catalog.MEDICINES:
            if is_generic(facility.code, medicine.code):
                result.add((facility.code, medicine.code))
    return sorted(result)


def is_generic(facility_code: str, medicine_code: str) -> bool:
    if pair_key(facility_code, medicine_code) in {
        pair_key(pair.facility, pair.medicine) for pair in scenarios.EXPLICIT_PAIRS
    }:
        return False
    if medicine_code in scenarios.EXPLICIT_ONLY_MEDICINES:
        return False
    facility = next(f for f in catalog.FACILITIES if f.code == facility_code)
    medicine = next(m for m in catalog.MEDICINES if m.code == medicine_code)
    if medicine.storage_requirement.value == "cold_chain" and not facility.has_cold_chain_storage:
        return False
    return not (
        facility.facility_type.value == "primary_clinic"
        and medicine_code in scenarios.CLINIC_EXCLUDED_MEDICINES
    )


def generic_adc(facility_code: str, medicine_code: str) -> int:
    facility = next(f for f in catalog.FACILITIES if f.code == facility_code)
    medicine = next(m for m in catalog.MEDICINES if m.code == medicine_code)
    scale = Decimal(str(facility.demand_scale))
    return max(1, _half_up(Decimal(medicine.base_daily_demand) * scale))
