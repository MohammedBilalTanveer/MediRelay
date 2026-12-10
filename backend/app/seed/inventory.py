"""Seed supplier options, opening inventory batches and incoming shipments."""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any

from app.seed import catalog, scenarios
from app.seed.pairs import generic_adc
from app.seed.plan import (
    SHELF_LIFE_DAYS,
    STOCK_SEED,
    SeedContext,
    batch_key,
    pair_key,
    seed_id,
)
from app.seed.scenarios import BatchSpec


def build_lead_times(context: SeedContext, pairs: list[tuple[str, str]]) -> None:
    effective_from = context.business_date - timedelta(days=365)
    suppliers = {supplier.code: supplier for supplier in catalog.SUPPLIERS}
    medicines = {medicine.code: medicine for medicine in catalog.MEDICINES}
    for facility_code, medicine_code in pairs:
        medicine = medicines[medicine_code]
        if (facility_code, medicine_code) not in scenarios.NO_LEAD_TIME_PAIRS:
            _lead_time_row(
                context,
                suppliers,
                medicines,
                medicine.primary_supplier,
                facility_code,
                medicine_code,
                effective_from,
                None,
            )
        if medicine_code in catalog.INACTIVE_SUPPLIER_MEDICINES:
            _lead_time_row(
                context,
                suppliers,
                medicines,
                "SUP-D",
                facility_code,
                medicine_code,
                effective_from,
                None,
            )
    supplier_code, facility_code, medicine_code, lead = scenarios.EXPIRED_LEAD_TIME
    _lead_time_row(
        context,
        suppliers,
        medicines,
        supplier_code,
        facility_code,
        medicine_code,
        effective_from,
        context.business_date - timedelta(days=31),
        lead,
    )


def _lead_time_row(
    context: SeedContext,
    suppliers: dict[str, catalog.SupplierSeed],
    medicines: dict[str, catalog.MedicineSeed],
    supplier_code: str,
    facility_code: str,
    medicine_code: str,
    effective_from: date,
    effective_to: date | None,
    lead_override: int | None = None,
) -> None:
    supplier = suppliers[supplier_code]
    medicine = medicines[medicine_code]
    pack = medicine.units_per_pack if supplier.pack_size_from_medicine else supplier.fixed_pack_size
    context.plan.rows["supplier_lead_times"].append(
        {
            "id": seed_id(
                "lead",
                f"{supplier_code}|{facility_code}|{medicine_code}|{effective_from}",
            ),
            "supplier_id": seed_id("supplier", supplier_code),
            "facility_id": context.plan.facility_ids[facility_code],
            "medicine_id": context.plan.medicine_ids[medicine_code],
            "lead_time_days": lead_override or supplier.lead_time_days,
            "minimum_order_quantity": supplier.minimum_order_quantity,
            "pack_size": pack,
            "effective_from": effective_from,
            "effective_to": effective_to,
        }
    )


def build_batches(context: SeedContext, pairs: list[tuple[str, str]]) -> None:
    rng = random.Random(STOCK_SEED)  # noqa: S311 - deterministic synthetic data, not crypto
    explicit = {pair_key(pair.facility, pair.medicine): pair for pair in scenarios.EXPLICIT_PAIRS}
    for facility_code, medicine_code in pairs:
        spec = explicit.get(pair_key(facility_code, medicine_code))
        if spec is not None:
            specs = spec.batches
        else:
            adc = generic_adc(facility_code, medicine_code)
            total = adc * rng.randint(60, 150)
            first = total * 2 // 5
            specs = (
                BatchSpec("A", first, rng.randint(150, 330)),
                BatchSpec("B", total - first, rng.randint(360, 700)),
            )
        for batch in specs:
            _batch_row(context, facility_code, medicine_code, batch)


def _batch_row(
    context: SeedContext,
    facility_code: str,
    medicine_code: str,
    spec: BatchSpec,
) -> None:
    context.batch_seq += 1
    key = batch_key(facility_code, medicine_code, spec.key)
    expires_on = context.business_date + timedelta(days=spec.expires_in_days)
    manufactured_on = min(
        expires_on - timedelta(days=SHELF_LIFE_DAYS),
        context.business_date - timedelta(days=120),
    )
    prefix = medicine_code.split("-", maxsplit=1)[0]
    row: dict[str, Any] = {
        "id": seed_id("batch", key),
        "facility_id": context.plan.facility_ids[facility_code],
        "medicine_id": context.plan.medicine_ids[medicine_code],
        "batch_number": f"{prefix}{context.business_date.year % 100:02d}-{context.batch_seq:05d}",
        "manufactured_on": manufactured_on,
        "expires_on": expires_on,
        "on_hand_quantity": spec.quantity,
        "reserved_quantity": 0,
        "status": spec.status.value,
        "storage_condition_status": "within_range",
        "source_reference": "seed:opening-balance",
    }
    context.plan.batch_rows[key] = row
    context.plan.rows["inventory_batches"].append(row)


def build_shipments(context: SeedContext) -> None:
    for shipment in scenarios.SHIPMENTS:
        context.plan.rows["incoming_shipments"].append(
            {
                "id": seed_id("shipment", shipment.reference_code),
                "supplier_id": seed_id("supplier", shipment.supplier),
                "facility_id": context.plan.facility_ids[shipment.facility],
                "medicine_id": context.plan.medicine_ids[shipment.medicine],
                "quantity": shipment.quantity,
                "expected_arrival_date": context.business_date
                + timedelta(days=shipment.arrival_in_days),
                "status": shipment.status.value,
                "reference_code": shipment.reference_code,
                "procurement_proposal_id": None,
            }
        )
