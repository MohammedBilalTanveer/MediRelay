"""Build the deterministic demo dataset as plain rows (pure: no DB, no clock, no IO).

Determinism (SEED_DATA_SPEC §1): every ID is a UUIDv5 of a stable key; consumption noise uses
`random.Random(20261207)` and generic stock layout `random.Random(20261208)`, both iterated in
(facility code, medicine code, date) order; all dates are offsets from the business date D.
"""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.algorithms.enums import (
    BatchStatus,
    ConsumptionDataStatus,
    MovementType,
    ReservationStatus,
    RouteStatus,
    SupplierStatus,
    TransferStatus,
)
from app.seed import catalog, scenarios
from app.seed.scenarios import BatchSpec, PairSpec

SEED_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://medirelay.test/seed/v1")
NOISE_SEED = 20261207
STOCK_SEED = 20261208
HISTORY_DAYS = 90
OPENING_BALANCE_DAYS_AGO = 30
SHELF_LIFE_DAYS = 730
DISPATCH_HANDLING_DAYS = 1  # DOMAIN_RULES §19 default (R4.5)
SEED_ALGORITHM_VERSION = "seed-history-1.0"
SOURCE_TYPE = "synthetic_seed"
TABLE_ORDER = (
    "roles",
    "facilities",
    "users",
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


def _pair_key(facility: str, medicine: str) -> str:
    return f"{facility}|{medicine}"


def _batch_key(facility: str, medicine: str, key: str) -> str:
    return f"{facility}|{medicine}|{key}"


def _half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass
class SeedPlan:
    business_date: date
    rows: dict[str, list[dict[str, Any]]] = field(
        default_factory=lambda: {table: [] for table in TABLE_ORDER}
    )
    user_ids: dict[str, uuid.UUID] = field(default_factory=dict)
    facility_ids: dict[str, uuid.UUID] = field(default_factory=dict)
    medicine_ids: dict[str, uuid.UUID] = field(default_factory=dict)
    batch_rows: dict[str, dict[str, Any]] = field(default_factory=dict)

    def counts(self) -> dict[str, int]:
        return {table: len(rows) for table, rows in self.rows.items()}


class _Builder:
    def __init__(self, business_date: date) -> None:
        self.d = business_date
        self.plan = SeedPlan(business_date)
        self.rows = self.plan.rows
        self.batch_seq = 0
        self.medicines = {m.code: m for m in catalog.MEDICINES}
        self.facilities = {f.code: f for f in catalog.FACILITIES}
        self.suppliers = {s.code: s for s in catalog.SUPPLIERS}
        self.explicit = {_pair_key(p.facility, p.medicine): p for p in scenarios.EXPLICIT_PAIRS}

    # -- helpers ---------------------------------------------------------------------------
    def day(self, offset: int) -> date:
        return self.d + timedelta(days=offset)

    def at(self, days_ago: int, hour: int) -> datetime:
        return datetime.combine(self.day(-days_ago), time(hour), tzinfo=UTC)

    def route_transit(self, origin: str, destination: str) -> int:
        km = catalog.DISTANCES_KM[frozenset((origin, destination))]
        return catalog.transit_days_for(km)

    # -- reference data --------------------------------------------------------------------
    def reference(self) -> None:
        for role, name in catalog.ROLE_NAMES.items():
            self.rows["roles"].append(
                {"id": seed_id("role", role.value), "code": role.value, "name": name}
            )
        for f in catalog.FACILITIES:
            fid = seed_id("facility", f.code)
            self.plan.facility_ids[f.code] = fid
            self.rows["facilities"].append(
                {
                    "id": fid,
                    "code": f.code,
                    "name": f.name,
                    "facility_type": f.facility_type.value,
                    "region": catalog.REGION,
                    "latitude": Decimal(f.latitude),
                    "longitude": Decimal(f.longitude),
                    "priority_tier": f.priority_tier,
                    "has_cold_chain_storage": f.has_cold_chain_storage,
                    "status": f.status.value,
                }
            )
        for u in catalog.USERS:
            uid = seed_id("user", u.email)
            self.plan.user_ids[u.email] = uid
            self.rows["users"].append(
                {
                    "id": uid,
                    "email": u.email,
                    "display_name": u.display_name,
                    "role_id": seed_id("role", u.role.value),
                    "facility_id": (
                        self.plan.facility_ids[u.facility_code] if u.facility_code else None
                    ),
                    "is_active": True,
                }
            )
        for m in catalog.MEDICINES:
            mid = seed_id("medicine", m.code)
            self.plan.medicine_ids[m.code] = mid
            self.rows["medicines"].append(
                {
                    "id": mid,
                    "code": m.code,
                    "name": m.name,
                    "active_ingredient": m.active_ingredient,
                    "strength": m.strength,
                    "dosage_form": m.dosage_form,
                    "route": m.route,
                    "base_unit": m.base_unit,
                    "units_per_pack": m.units_per_pack,
                    "storage_requirement": m.storage_requirement.value,
                    "is_active": True,
                }
            )
        for s in catalog.SUPPLIERS:
            self.rows["suppliers"].append(
                {
                    "id": seed_id("supplier", s.code),
                    "code": s.code,
                    "name": s.name,
                    "status": (
                        SupplierStatus.ACTIVE if s.active else SupplierStatus.INACTIVE
                    ).value,
                }
            )
        codes = sorted(self.facilities)
        for origin in codes:
            for destination in codes:
                if origin == destination:
                    continue
                km = catalog.DISTANCES_KM[frozenset((origin, destination))]
                cold = not ({origin, destination} & catalog.NON_COLD_CHAIN_FACILITIES)
                unavailable = (origin, destination) in catalog.UNAVAILABLE_ROUTES
                self.rows["transport_routes"].append(
                    {
                        "id": seed_id("route", f"{origin}>{destination}"),
                        "from_facility_id": self.plan.facility_ids[origin],
                        "to_facility_id": self.plan.facility_ids[destination],
                        "transit_days": catalog.transit_days_for(km),
                        "distance_km": Decimal(km),
                        "cold_chain_capable": cold,
                        "status": (
                            RouteStatus.UNAVAILABLE if unavailable else RouteStatus.AVAILABLE
                        ).value,
                        "is_synthetic": True,
                    }
                )

    # -- pairs -----------------------------------------------------------------------------
    def pairs(self) -> list[tuple[str, str]]:
        """Every seeded (facility, medicine) pair, sorted by codes."""
        result: set[tuple[str, str]] = {(p.facility, p.medicine) for p in scenarios.EXPLICIT_PAIRS}
        for f in catalog.FACILITIES:
            for m in catalog.MEDICINES:
                if self.is_generic(f.code, m.code):
                    result.add((f.code, m.code))
        return sorted(result)

    def is_generic(self, facility: str, medicine: str) -> bool:
        if _pair_key(facility, medicine) in self.explicit:
            return False
        if medicine in scenarios.EXPLICIT_ONLY_MEDICINES:
            return False
        f = self.facilities[facility]
        m = self.medicines[medicine]
        if m.storage_requirement.value == "cold_chain" and not f.has_cold_chain_storage:
            return False
        return not (
            f.facility_type.value == "primary_clinic"
            and medicine in scenarios.CLINIC_EXCLUDED_MEDICINES
        )

    def generic_adc(self, facility: str, medicine: str) -> int:
        scale = Decimal(str(self.facilities[facility].demand_scale))
        return max(1, _half_up(Decimal(self.medicines[medicine].base_daily_demand) * scale))

    def lead_times(self, pairs: list[tuple[str, str]]) -> None:
        effective_from = self.day(-365)
        for facility, medicine in pairs:
            m = self.medicines[medicine]
            if (facility, medicine) not in scenarios.NO_LEAD_TIME_PAIRS:
                self._lead_time_row(m.primary_supplier, facility, medicine, effective_from, None)
            if medicine in catalog.INACTIVE_SUPPLIER_MEDICINES:
                self._lead_time_row("SUP-D", facility, medicine, effective_from, None)
        supplier, facility, medicine, lead = scenarios.EXPIRED_LEAD_TIME
        self._lead_time_row(supplier, facility, medicine, effective_from, self.day(-31), lead)

    def _lead_time_row(
        self,
        supplier_code: str,
        facility: str,
        medicine: str,
        effective_from: date,
        effective_to: date | None,
        lead_override: int | None = None,
    ) -> None:
        supplier = self.suppliers[supplier_code]
        m = self.medicines[medicine]
        pack = m.units_per_pack if supplier.pack_size_from_medicine else supplier.fixed_pack_size
        self.rows["supplier_lead_times"].append(
            {
                "id": seed_id("lead", f"{supplier_code}|{facility}|{medicine}|{effective_from}"),
                "supplier_id": seed_id("supplier", supplier_code),
                "facility_id": self.plan.facility_ids[facility],
                "medicine_id": self.plan.medicine_ids[medicine],
                "lead_time_days": lead_override or supplier.lead_time_days,
                "minimum_order_quantity": supplier.minimum_order_quantity,
                "pack_size": pack,
                "effective_from": effective_from,
                "effective_to": effective_to,
            }
        )

    def batches(self, pairs: list[tuple[str, str]]) -> None:
        rng = random.Random(STOCK_SEED)  # noqa: S311 - deterministic synthetic data, not crypto
        for facility, medicine in pairs:
            spec = self.explicit.get(_pair_key(facility, medicine))
            if spec is not None:
                specs = spec.batches
            else:
                adc = self.generic_adc(facility, medicine)
                total = adc * rng.randint(60, 150)
                first = total * 2 // 5
                specs = (
                    BatchSpec("A", first, rng.randint(150, 330)),
                    BatchSpec("B", total - first, rng.randint(360, 700)),
                )
            for batch in specs:
                self._batch_row(facility, medicine, batch)

    def _batch_row(self, facility: str, medicine: str, spec: BatchSpec) -> None:
        self.batch_seq += 1
        key = _batch_key(facility, medicine, spec.key)
        expires_on = self.day(spec.expires_in_days)
        manufactured_on = min(expires_on - timedelta(days=SHELF_LIFE_DAYS), self.day(-120))
        prefix = medicine.split("-")[0]
        row: dict[str, Any] = {
            "id": seed_id("batch", key),
            "facility_id": self.plan.facility_ids[facility],
            "medicine_id": self.plan.medicine_ids[medicine],
            "batch_number": f"{prefix}{self.d.year % 100:02d}-{self.batch_seq:05d}",
            "manufactured_on": manufactured_on,
            "expires_on": expires_on,
            "on_hand_quantity": spec.quantity,
            "reserved_quantity": 0,
            "status": spec.status.value,
            "storage_condition_status": "within_range",
            "source_reference": "seed:opening-balance",
        }
        self.plan.batch_rows[key] = row
        self.rows["inventory_batches"].append(row)

    def consumption(self, pairs: list[tuple[str, str]]) -> None:
        rng = random.Random(NOISE_SEED)  # noqa: S311 - deterministic synthetic data, not crypto
        for facility, medicine in pairs:
            spec = self.explicit.get(_pair_key(facility, medicine))
            for days_ago in range(HISTORY_DAYS, 0, -1):
                status, quantity = self._consumption_value(spec, facility, medicine, days_ago, rng)
                if status is None:
                    continue
                self.rows["consumption_records"].append(
                    {
                        "id": seed_id("consumption", f"{facility}|{medicine}|{days_ago}"),
                        "facility_id": self.plan.facility_ids[facility],
                        "medicine_id": self.plan.medicine_ids[medicine],
                        "consumption_date": self.day(-days_ago),
                        "quantity_consumed": quantity,
                        "data_status": status.value,
                        "source_type": SOURCE_TYPE,
                    }
                )

    def _consumption_value(
        self,
        spec: PairSpec | None,
        facility: str,
        medicine: str,
        days_ago: int,
        rng: random.Random,
    ) -> tuple[ConsumptionDataStatus | None, int | None]:
        if spec is None:
            adc = self.generic_adc(facility, medicine)
            noise = rng.randint(-15, 15)
            return ConsumptionDataStatus.OBSERVED, _half_up(Decimal(adc * (100 + noise)) / 100)
        if spec.pattern == "sparse":
            if days_ago in scenarios.SPARSE_OBSERVED:
                return ConsumptionDataStatus.OBSERVED, scenarios.SPARSE_OBSERVED[days_ago]
            if days_ago <= scenarios.SPARSE_MISSING_DAYS:
                return ConsumptionDataStatus.MISSING, None
            return None, None  # no record at all (also missing, F2)
        if spec.pattern == "imputed" and days_ago in scenarios.IMPUTED_DAYS:
            return ConsumptionDataStatus.IMPUTED, spec.daily
        return ConsumptionDataStatus.OBSERVED, spec.daily

    def shipments(self) -> None:
        for s in scenarios.SHIPMENTS:
            self.rows["incoming_shipments"].append(
                {
                    "id": seed_id("shipment", s.reference_code),
                    "supplier_id": seed_id("supplier", s.supplier),
                    "facility_id": self.plan.facility_ids[s.facility],
                    "medicine_id": self.plan.medicine_ids[s.medicine],
                    "quantity": s.quantity,
                    "expected_arrival_date": self.day(s.arrival_in_days),
                    "status": s.status.value,
                    "reference_code": s.reference_code,
                    "procurement_proposal_id": None,
                }
            )

    # -- history: transfers, reservations, ledger, audit ------------------------------------
    def history(self) -> None:
        dispatched: dict[str, int] = {}
        for spec in scenarios.TRANSFERS:
            donor_key = _batch_key(spec.donor, spec.medicine, spec.donor_batch_key)
            if spec.dispatched_days_ago is not None:
                dispatched[donor_key] = dispatched.get(donor_key, 0) + spec.quantity
        opening_date = self.day(-OPENING_BALANCE_DAYS_AGO)
        for key, row in self.plan.batch_rows.items():
            self._movement(
                row["id"],
                MovementType.OPENING_BALANCE,
                row["on_hand_quantity"] + dispatched.get(key, 0),
                opening_date,
                None,
                None,
                None,
                f"opening|{key}",
            )
        for spec in scenarios.TRANSFERS:
            self._transfer(spec)
        for event in scenarios.BATCH_STATUS_EVENTS:
            row = self.plan.batch_rows[_batch_key(event.facility, event.medicine, event.batch_key)]
            self._audit(
                self.plan.user_ids[event.actor],
                "BATCH_STATUS_CHANGED",
                "inventory_batch",
                row["id"],
                {"status": BatchStatus.AVAILABLE.value},
                {"status": event.new_status.value},
                event.reason,
                self.at(event.days_ago, 11),
            )

    def _transfer(self, spec: scenarios.TransferSpec) -> None:
        donor_row = self.plan.batch_rows[
            _batch_key(spec.donor, spec.medicine, spec.donor_batch_key)
        ]
        transit = self.route_transit(spec.donor, spec.recipient)
        tid = seed_id("transfer", spec.code)
        creator = self.plan.user_ids[spec.created_by]
        approver = self.plan.user_ids[scenarios.APPROVER]
        created_at = self.at(spec.created_days_ago, 9)
        status = spec.status
        reviewed_at = (
            self.at(spec.reviewed_days_ago, 10) if spec.reviewed_days_ago is not None else None
        )
        dispatched_at = (
            self.at(spec.dispatched_days_ago, 8) if spec.dispatched_days_ago is not None else None
        )
        received_at = (
            self.at(spec.received_days_ago, 15) if spec.received_days_ago is not None else None
        )
        expected_arrival = (
            self.day(-spec.dispatched_days_ago + transit)
            if spec.dispatched_days_ago is not None
            else None
        )
        self.rows["transfer_proposals"].append(
            {
                "id": tid,
                "proposal_code": spec.code,
                "donor_facility_id": self.plan.facility_ids[spec.donor],
                "recipient_facility_id": self.plan.facility_ids[spec.recipient],
                "medicine_id": self.plan.medicine_ids[spec.medicine],
                "route_id": seed_id("route", f"{spec.donor}>{spec.recipient}"),
                "status": status.value,
                "proposed_quantity": spec.quantity,
                "estimated_transport_days": transit,
                "proposed_arrival_date": self.day(
                    -spec.created_days_ago + DISPATCH_HANDLING_DAYS + transit
                ),
                "expected_arrival_date": expected_arrival,
                "decision_summary": (
                    f"Seeded demo history: transfer {spec.quantity} {spec.medicine} units "
                    f"from {spec.donor} to {spec.recipient}."
                ),
                "evidence": {
                    "seeded": True,
                    "note": "Synthetic history record created by the demo seed; "
                    "not produced by the redistribution engine.",
                },
                "notes": None,
                "status_reason": spec.status_reason,
                "algorithm_version": SEED_ALGORITHM_VERSION,
                "created_by": creator,
                "reviewed_by": approver if reviewed_at is not None else None,
                "reviewed_at": reviewed_at,
                "dispatched_at": dispatched_at,
                "received_at": received_at,
                "created_at": created_at,
                "updated_at": received_at or dispatched_at or reviewed_at or created_at,
            }
        )
        self.rows["transfer_items"].append(
            {
                "id": seed_id("transfer_item", spec.code),
                "transfer_proposal_id": tid,
                "inventory_batch_id": donor_row["id"],
                "quantity": spec.quantity,
                "expiry_date_at_proposal": donor_row["expires_on"],
            }
        )
        self._audit(
            creator,
            "TRANSFER_PROPOSED",
            "transfer_proposal",
            tid,
            None,
            {"status": "proposed", "quantity": spec.quantity},
            None,
            created_at,
        )
        if status is TransferStatus.REJECTED:
            self._audit(
                approver,
                "TRANSFER_REJECTED",
                "transfer_proposal",
                tid,
                {"status": "proposed"},
                {"status": "rejected"},
                spec.status_reason,
                reviewed_at,
            )
            return
        if reviewed_at is None:
            return
        self._audit(
            approver,
            "TRANSFER_APPROVED",
            "transfer_proposal",
            tid,
            {"status": "proposed"},
            {"status": "approved"},
            None,
            reviewed_at,
        )
        rid = seed_id("reservation", spec.code)
        active = status is TransferStatus.APPROVED
        self.rows["stock_reservations"].append(
            {
                "id": rid,
                "inventory_batch_id": donor_row["id"],
                "transfer_proposal_id": tid,
                "quantity": spec.quantity,
                "status": (
                    ReservationStatus.ACTIVE if active else ReservationStatus.CONSUMED
                ).value,
                "created_at": reviewed_at,
                "released_at": None if active else dispatched_at,
            }
        )
        if active:
            donor_row["reserved_quantity"] += spec.quantity
        self._audit(
            approver,
            "RESERVATION_CREATED",
            "stock_reservation",
            rid,
            None,
            {"status": "active", "quantity": spec.quantity},
            None,
            reviewed_at,
        )
        if dispatched_at is None or spec.dispatched_days_ago is None:
            return
        self._movement(
            donor_row["id"],
            MovementType.TRANSFER_DISPATCH,
            -spec.quantity,
            self.day(-spec.dispatched_days_ago),
            "transfer_proposal",
            tid,
            approver,
            f"dispatch|{spec.code}",
            dispatched_at,
        )
        self._audit(
            approver,
            "TRANSFER_DISPATCHED_SIMULATED",
            "transfer_proposal",
            tid,
            {"status": "approved"},
            {"status": "dispatched_simulated"},
            None,
            dispatched_at,
        )
        self._audit(
            approver,
            "RESERVATION_CONSUMED",
            "stock_reservation",
            rid,
            {"status": "active"},
            {"status": "consumed"},
            None,
            dispatched_at,
        )
        if received_at is None or spec.received_days_ago is None:
            return
        received_key = _batch_key(spec.recipient, spec.medicine, f"from:{spec.code}")
        received_row: dict[str, Any] = {
            **donor_row,
            "id": seed_id("batch", received_key),
            "facility_id": self.plan.facility_ids[spec.recipient],
            "on_hand_quantity": spec.quantity,
            "reserved_quantity": 0,
            "status": BatchStatus.AVAILABLE.value,
            "source_reference": spec.code,
        }
        self.plan.batch_rows[received_key] = received_row
        self.rows["inventory_batches"].append(received_row)
        self._movement(
            received_row["id"],
            MovementType.TRANSFER_RECEIPT,
            spec.quantity,
            self.day(-spec.received_days_ago),
            "transfer_proposal",
            tid,
            approver,
            f"receipt|{spec.code}",
            received_at,
        )
        self._audit(
            approver,
            "TRANSFER_RECEIVED_SIMULATED",
            "transfer_proposal",
            tid,
            {"status": "dispatched_simulated"},
            {"status": "received_simulated"},
            None,
            received_at,
        )

    def _movement(
        self,
        batch_id: uuid.UUID,
        movement_type: MovementType,
        delta: int,
        business_date: date,
        reference_type: str | None,
        reference_id: uuid.UUID | None,
        actor: uuid.UUID | None,
        key: str,
        created_at: datetime | None = None,
    ) -> None:
        self.rows["inventory_movements"].append(
            {
                "id": seed_id("movement", key),
                "inventory_batch_id": batch_id,
                "movement_type": movement_type.value,
                "quantity_delta": delta,
                "reference_type": reference_type,
                "reference_id": reference_id,
                "actor_user_id": actor,
                "business_date": business_date,
                "created_at": created_at or datetime.combine(business_date, time(6), tzinfo=UTC),
            }
        )

    def _audit(
        self,
        actor: uuid.UUID | None,
        action: str,
        entity_type: str,
        entity_id: uuid.UUID | None,
        before: dict[str, Any] | None,
        after: dict[str, Any] | None,
        reason: str | None,
        created_at: datetime | None,
    ) -> None:
        index = len(self.rows["audit_logs"])
        self.rows["audit_logs"].append(
            {
                "id": seed_id("audit", f"{index}|{action}|{entity_id}"),
                "actor_user_id": actor,
                "action": action,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "before_state": before,
                "after_state": after,
                "reason": reason,
                "created_at": created_at,
            }
        )

    def build(self) -> SeedPlan:
        self.reference()
        pairs = self.pairs()
        self.lead_times(pairs)
        self.batches(pairs)
        self.consumption(pairs)
        self.shipments()
        self.history()
        self.rows["audit_logs"].sort(key=lambda r: r["created_at"])
        return self.plan


def build_seed_plan(business_date: date) -> SeedPlan:
    """Return the full deterministic dataset for `business_date` (D)."""
    return _Builder(business_date).build()
