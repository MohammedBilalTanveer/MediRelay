"""Seed facility, medicine, supplier and route reference rows."""

from __future__ import annotations

import uuid
from decimal import Decimal

from app.algorithms.enums import RouteStatus, SupplierStatus
from app.seed import catalog
from app.seed.plan import SeedContext, seed_id

DEMO_ORGANIZATION_ID = uuid.UUID("6f0d54a7-5a11-4a78-a8c5-1ec1bb9b5d31")


def build_reference(context: SeedContext) -> None:
    plan = context.plan
    rows = plan.rows
    for facility in catalog.FACILITIES:
        facility_id = seed_id("facility", facility.code)
        plan.facility_ids[facility.code] = facility_id
        rows["facilities"].append(
            {
                "id": facility_id,
                "organization_id": DEMO_ORGANIZATION_ID,
                "code": facility.code,
                "name": facility.name,
                "facility_type": facility.facility_type.value,
                "region": facility.region,
                "latitude": Decimal(facility.latitude),
                "longitude": Decimal(facility.longitude),
                "priority_tier": facility.priority_tier,
                "has_cold_chain_storage": facility.has_cold_chain_storage,
                "status": facility.status.value,
            }
        )
    for medicine in catalog.MEDICINES:
        medicine_id = seed_id("medicine", medicine.code)
        plan.medicine_ids[medicine.code] = medicine_id
        rows["medicines"].append(
            {
                "id": medicine_id,
                "code": medicine.code,
                "name": medicine.name,
                "active_ingredient": medicine.active_ingredient,
                "strength": medicine.strength,
                "dosage_form": medicine.dosage_form,
                "route": medicine.route,
                "base_unit": medicine.base_unit,
                "units_per_pack": medicine.units_per_pack,
                "storage_requirement": medicine.storage_requirement.value,
                "is_active": True,
            }
        )
    for supplier in catalog.SUPPLIERS:
        rows["suppliers"].append(
            {
                "id": seed_id("supplier", supplier.code),
                "code": supplier.code,
                "name": supplier.name,
                "status": (
                    SupplierStatus.ACTIVE if supplier.active else SupplierStatus.INACTIVE
                ).value,
            }
        )
    codes = sorted(facility.code for facility in catalog.FACILITIES)
    for origin in codes:
        for destination in codes:
            km = catalog.DISTANCES_KM.get(frozenset((origin, destination)))
            if origin == destination or km is None:
                continue
            cold = not ({origin, destination} & catalog.NON_COLD_CHAIN_FACILITIES)
            unavailable = (origin, destination) in catalog.UNAVAILABLE_ROUTES
            rows["transport_routes"].append(
                {
                    "id": seed_id("route", f"{origin}>{destination}"),
                    "from_facility_id": plan.facility_ids[origin],
                    "to_facility_id": plan.facility_ids[destination],
                    "transit_days": catalog.transit_days_for(km),
                    "distance_km": Decimal(km),
                    "cold_chain_capable": cold,
                    "status": (
                        RouteStatus.UNAVAILABLE if unavailable else RouteStatus.AVAILABLE
                    ).value,
                    "is_synthetic": True,
                }
            )
