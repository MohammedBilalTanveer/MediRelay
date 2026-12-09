"""Canonical scenario snapshot JSON and hash helpers."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from typing import Any

from app.algorithms.scenario_snapshot import NetworkSnapshot
from app.algorithms.types import ConsumptionRecord


def canonical_json(document: Any) -> str:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_hex(document: Any) -> str:
    return hashlib.sha256(canonical_json(document).encode("ascii")).hexdigest()


def _consumption_digest(records: Sequence[ConsumptionRecord]) -> dict[str, Any]:
    rows = [
        [record.day.isoformat(), record.quantity, record.data_status.value] for record in records
    ]
    return {
        "records": len(rows),
        "units": sum(record.quantity or 0 for record in records),
        "first": rows[0][0] if rows else None,
        "last": rows[-1][0] if rows else None,
        "sha256": sha256_hex(rows),
    }


def snapshot_document(snapshot: NetworkSnapshot) -> dict[str, Any]:
    """Compact JSON-safe snapshot with consumption reduced to a stable digest."""
    return {
        "as_of": snapshot.as_of.isoformat(),
        "facilities": [
            [
                facility.facility_id,
                facility.code,
                facility.status.value,
                facility.has_cold_chain_storage,
            ]
            for facility in snapshot.facilities
        ],
        "medicines": [
            [
                medicine.medicine_id,
                medicine.storage_requirement.value,
                medicine.presentation_verified,
            ]
            for medicine in snapshot.medicines
        ],
        "routes": [
            [
                snapshot_route.route.route_id,
                snapshot_route.from_facility_id,
                snapshot_route.to_facility_id,
                snapshot_route.route.transit_days,
                snapshot_route.route.cold_chain_capable,
                snapshot_route.route.status.value,
            ]
            for snapshot_route in snapshot.routes
        ],
        "pairs": [
            {
                "facility_id": pair.facility_id,
                "medicine_id": pair.medicine_id,
                "batches": [
                    [
                        batch.batch_id,
                        batch.batch_number,
                        batch.expires_on.isoformat() if batch.expires_on else None,
                        batch.on_hand,
                        batch.reserved,
                        batch.status.value,
                    ]
                    for batch in pair.data.batches
                ],
                "inbound": [
                    [
                        inbound.source_type.value,
                        inbound.source_id,
                        inbound.quantity,
                        inbound.expected_arrival_date.isoformat(),
                        inbound.shipment_status.value if inbound.shipment_status else None,
                        inbound.transfer_status.value if inbound.transfer_status else None,
                    ]
                    for inbound in pair.data.inbound
                ],
                "suppliers": [
                    [
                        supplier.supplier_id,
                        supplier.supplier_active,
                        supplier.lead_time_days,
                        supplier.effective_from.isoformat(),
                        supplier.effective_to.isoformat() if supplier.effective_to else None,
                        supplier.minimum_order_quantity,
                        supplier.pack_size,
                    ]
                    for supplier in pair.data.supplier_options
                ],
                "consumption": _consumption_digest(pair.data.consumption),
            }
            for pair in snapshot.pairs
        ],
    }
