"""Database-backed scenario snapshot construction."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms import scenario as sc
from app.algorithms.enums import (
    FacilityStatus,
    RouteStatus,
    StorageRequirement,
)
from app.algorithms.redistribution import (
    FacilityInfo,
    MedicineInfo,
    PairData,
    RouteInfo,
)
from app.models import Facility, Medicine, TransportRoute
from app.repositories.analytics_inputs import load_pair_inputs


def build_snapshot(session: Session, as_of: date) -> sc.NetworkSnapshot:
    facilities = tuple(
        FacilityInfo(
            str(facility.id),
            facility.code,
            FacilityStatus(facility.status),
            facility.has_cold_chain_storage,
        )
        for facility in session.scalars(select(Facility).order_by(Facility.code))
    )
    medicines = tuple(
        MedicineInfo(
            str(medicine.id),
            StorageRequirement(medicine.storage_requirement),
            bool(
                all(
                    value and value.strip()
                    for value in (
                        medicine.strength,
                        medicine.dosage_form,
                        medicine.route,
                        medicine.base_unit,
                    )
                )
            ),
        )
        for medicine in session.scalars(select(Medicine).order_by(Medicine.code))
    )
    routes = tuple(
        sc.SnapshotRoute(
            str(route.from_facility_id),
            str(route.to_facility_id),
            RouteInfo(
                str(route.id),
                route.transit_days,
                route.cold_chain_capable,
                RouteStatus(route.status),
            ),
        )
        for route in session.scalars(
            select(TransportRoute).order_by(
                TransportRoute.from_facility_id,
                TransportRoute.to_facility_id,
                TransportRoute.id,
            )
        )
    )
    pairs = tuple(
        sc.SnapshotPair(
            str(key[0]),
            str(key[1]),
            PairData(
                pair.batches,
                pair.consumption,
                pair.inbound,
                pair.supplier_options,
            ),
        )
        for key, pair in load_pair_inputs(session, as_of).items()
    )
    return sc.NetworkSnapshot(as_of, facilities, medicines, routes, pairs)
