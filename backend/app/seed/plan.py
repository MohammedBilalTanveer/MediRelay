"""Shared pure seed-plan types and deterministic identity helpers."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Any

SEED_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://medirelay.test/seed/v1")
NOISE_SEED = 20261207
STOCK_SEED = 20261208
HISTORY_DAYS = 90
OPENING_BALANCE_DAYS_AGO = 30
SHELF_LIFE_DAYS = 730
DISPATCH_HANDLING_DAYS = 1
SEED_ALGORITHM_VERSION = "seed-history-1.0"
SOURCE_TYPE = "synthetic_seed"

TABLE_ORDER = (
    "facilities",
    "medicines",
    "suppliers",
    "supplier_lead_times",
    "transport_routes",
    "inventory_batches",
    "consumption_records",
    "incoming_shipments",
    "transfer_proposals",
    "transfer_items",
    "stock_reservations",
    "inventory_movements",
    "audit_logs",
)


def seed_id(kind: str, key: str) -> uuid.UUID:
    """Stable UUID for a seeded record (same key -> same ID on every run)."""
    return uuid.uuid5(SEED_NAMESPACE, f"{kind}:{key}")


def pair_key(facility: str, medicine: str) -> str:
    return f"{facility}|{medicine}"


def batch_key(facility: str, medicine: str, key: str) -> str:
    return f"{facility}|{medicine}|{key}"


@dataclass
class SeedPlan:
    business_date: date
    rows: dict[str, list[dict[str, Any]]] = field(
        default_factory=lambda: {table: [] for table in TABLE_ORDER}
    )
    facility_ids: dict[str, uuid.UUID] = field(default_factory=dict)
    medicine_ids: dict[str, uuid.UUID] = field(default_factory=dict)
    batch_rows: dict[str, dict[str, Any]] = field(default_factory=dict)

    def counts(self) -> dict[str, int]:
        return {table: len(rows) for table, rows in self.rows.items()}


@dataclass
class SeedContext:
    business_date: date
    plan: SeedPlan
    batch_seq: int = 0
