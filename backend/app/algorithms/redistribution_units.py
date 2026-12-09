"""Decimal-to-integer rounding helpers for redistribution calculations."""

from __future__ import annotations

import math
from decimal import Decimal

_TOLERANCE = Decimal("1E-9")


def ceil_units(value: Decimal) -> int:
    """C3 ceil that ignores sub-1e-9 Decimal dust."""
    return math.ceil(value.quantize(_TOLERANCE))


def floor_units(value: Decimal) -> int:
    """C3 floor that ignores sub-1e-9 Decimal dust."""
    return math.floor(value.quantize(_TOLERANCE))
