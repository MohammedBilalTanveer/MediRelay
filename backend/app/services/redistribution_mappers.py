"""Adapters between ORM rows, redistribution inputs and response schemas."""

from __future__ import annotations

import uuid
from collections.abc import Mapping

from app.algorithms.enums import FacilityStatus, RouteStatus, StorageRequirement
from app.algorithms.redistribution import (
    DonorCandidate,
    FacilityInfo,
    MedicineInfo,
    PairData,
    RouteInfo,
)
from app.models import Facility, Medicine, TransportRoute
from app.repositories.analytics_inputs import PairInputs
from app.schemas.redistribution import CandidateBatch, DonorCandidateOut
from app.schemas.refs import WarningItem
from app.services.refs import facility_ref


def facility_info(facility: Facility) -> FacilityInfo:
    return FacilityInfo(
        facility_id=str(facility.id),
        code=facility.code,
        status=FacilityStatus(facility.status),
        has_cold_chain_storage=facility.has_cold_chain_storage,
    )


def route_info(route: TransportRoute | None) -> RouteInfo | None:
    if route is None:
        return None
    return RouteInfo(
        route_id=str(route.id),
        transit_days=route.transit_days,
        cold_chain_capable=route.cold_chain_capable,
        status=RouteStatus(route.status),
    )


def medicine_info(medicine: Medicine) -> MedicineInfo:
    verified = all(
        value and value.strip()
        for value in (medicine.strength, medicine.dosage_form, medicine.route, medicine.base_unit)
    )
    return MedicineInfo(
        medicine_id=str(medicine.id),
        storage_requirement=StorageRequirement(medicine.storage_requirement),
        presentation_verified=bool(verified),
    )


def pair_data(pair: PairInputs | None) -> PairData:
    if pair is None:
        return PairData()
    return PairData(
        batches=pair.batches,
        consumption=pair.consumption,
        inbound=pair.inbound,
        supplier_options=pair.supplier_options,
    )


def candidate_out(
    candidate: DonorCandidate, facilities: Mapping[str, Facility]
) -> DonorCandidateOut:
    return DonorCandidateOut(
        donor=facility_ref(facilities[candidate.donor.facility_id]),
        status=candidate.status,
        is_preventive=candidate.is_preventive,
        transfer_quantity=candidate.transfer_quantity,
        route_id=uuid.UUID(candidate.route.route_id) if candidate.route is not None else None,
        estimated_transport_days=candidate.estimated_transport_days,
        estimated_arrival_date=candidate.estimated_arrival_date,
        batches=[
            CandidateBatch(
                batch_id=uuid.UUID(batch.batch_id),
                batch_number=batch.batch_number,
                expires_on=batch.expires_on,
                available_quantity=batch.available_quantity,
                absorbable_units=batch.absorbable_units,
                quantity=batch.quantity,
            )
            for batch in candidate.batches
        ],
        donor_usable_available_before=candidate.donor_usable_available_before,
        donor_protected_quantity=candidate.donor_protected_quantity,
        donor_surplus=candidate.donor_surplus,
        donor_usable_available_after=candidate.donor_usable_available_after,
        units_rescued_from_expiry=candidate.units_rescued_from_expiry,
        reason_codes=[str(reason) for reason in candidate.reason_codes],
        warnings=[
            WarningItem(code=warning.code, message=warning.message)
            for warning in candidate.warnings
        ],
    )
