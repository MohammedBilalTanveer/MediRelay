"""Deterministic synthetic seed-plan orchestration.

Pure: no database, system clock or I/O. Implementation phases live in focused seed modules.
"""

from __future__ import annotations

from datetime import date

from app.seed.consumption import build_consumption
from app.seed.history import build_history
from app.seed.inventory import build_batches, build_lead_times, build_shipments
from app.seed.pairs import build_pairs
from app.seed.plan import (
    HISTORY_DAYS,
    TABLE_ORDER,
    SeedContext,
    SeedPlan,
    seed_id,
)
from app.seed.reference import build_reference

__all__ = [
    "HISTORY_DAYS",
    "TABLE_ORDER",
    "SeedPlan",
    "build_seed_plan",
    "seed_id",
]


def build_seed_plan(business_date: date) -> SeedPlan:
    """Return the full deterministic dataset for `business_date`."""
    context = SeedContext(
        business_date=business_date,
        plan=SeedPlan(business_date=business_date),
    )
    build_reference(context)
    pairs = build_pairs(context)
    build_lead_times(context, pairs)
    build_batches(context, pairs)
    build_consumption(context, pairs)
    build_shipments(context)
    build_history(context)
    context.plan.rows["audit_logs"].sort(key=lambda row: row["created_at"])
    return context.plan
