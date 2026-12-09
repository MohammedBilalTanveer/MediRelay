"""Compatibility facade for the modular redistribution engine.

Domain stages live in focused redistribution_* modules; public names remain stable for
services, scripts and tests.
"""

from __future__ import annotations

from app.algorithms.redistribution_options import (
    MAX_HORIZON_DAYS,
    MIN_HORIZON_DAYS,
    find_recipient_options,
    find_redistribution_options,
)
from app.algorithms.redistribution_types import (
    BatchAllocation,
    DonorCandidate,
    DonorInput,
    FacilityInfo,
    MedicineInfo,
    PairData,
    RecipientCandidate,
    RecipientInput,
    RecipientOptionsResult,
    RecipientSummary,
    RedistributionResult,
    RouteInfo,
)
from app.algorithms.redistribution_units import ceil_units, floor_units

__all__ = [
    "MAX_HORIZON_DAYS",
    "MIN_HORIZON_DAYS",
    "BatchAllocation",
    "DonorCandidate",
    "DonorInput",
    "FacilityInfo",
    "MedicineInfo",
    "PairData",
    "RecipientCandidate",
    "RecipientInput",
    "RecipientOptionsResult",
    "RecipientSummary",
    "RedistributionResult",
    "RouteInfo",
    "ceil_units",
    "find_recipient_options",
    "find_redistribution_options",
    "floor_units",
]
