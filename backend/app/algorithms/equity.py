"""Resource-equity diagnostic (DOMAIN_RULES §22, equity-diagnostic-1.0.0). Pure, counts only.

Diagnostic only: the result never feeds feasibility, ranking, plan choice or any quantity.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.algorithms.enums import ReasonCode


@dataclass(frozen=True, slots=True)
class FacilityEquityInput:
    facility_id: str
    critical_pairs: int
    high_pairs: int
    transfers_received: int
    transfers_sent: int
    inbound_pending: int


@dataclass(frozen=True, slots=True)
class FacilityEquity:
    facility_id: str
    critical_pairs: int
    high_pairs: int
    share_of_network_critical_high_pct: Decimal
    transfers_received: int
    transfers_sent: int
    inbound_pending: int
    underserved: bool
    reason_codes: tuple[ReasonCode, ...]


def assess_equity(rows: Sequence[FacilityEquityInput]) -> tuple[FacilityEquity, ...]:
    """EQ1/EQ2, returned in input order."""
    network_total = sum(r.critical_pairs + r.high_pairs for r in rows)
    results: list[FacilityEquity] = []
    for row in rows:
        own = row.critical_pairs + row.high_pairs
        share = (
            (Decimal(own) / Decimal(network_total) * 100).quantize(
                Decimal("0.1"), rounding=ROUND_HALF_UP
            )
            if network_total
            else Decimal("0.0")
        )
        underserved = (
            row.critical_pairs >= 1
            and row.transfers_received == 0
            and any(
                other.facility_id != row.facility_id
                and other.critical_pairs < row.critical_pairs
                and other.transfers_received >= 1
                for other in rows
            )
        )
        results.append(
            FacilityEquity(
                facility_id=row.facility_id,
                critical_pairs=row.critical_pairs,
                high_pairs=row.high_pairs,
                share_of_network_critical_high_pct=share,
                transfers_received=row.transfers_received,
                transfers_sent=row.transfers_sent,
                inbound_pending=row.inbound_pending,
                underserved=underserved,
                reason_codes=(ReasonCode.UNDERSERVED_FACILITY,) if underserved else (),
            )
        )
    return tuple(results)
