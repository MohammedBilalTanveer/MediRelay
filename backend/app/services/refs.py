"""ORM -> contract reference shapes."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import FacilityStatus, FacilityType, StorageRequirement
from app.models import Facility, Medicine
from app.schemas.refs import FacilityRef, MedicineRef


def facility_ref(f: Facility) -> FacilityRef:
    return FacilityRef(
        id=f.id,
        code=f.code,
        name=f.name,
        facility_type=FacilityType(f.facility_type),
        status=FacilityStatus(f.status),
    )


def medicine_ref(m: Medicine) -> MedicineRef:
    return MedicineRef(
        id=m.id,
        code=m.code,
        name=m.name,
        strength=m.strength,
        dosage_form=m.dosage_form,
        route=m.route,
        base_unit=m.base_unit,
        storage_requirement=StorageRequirement(m.storage_requirement),
    )


def load_refs(
    session: Session,
) -> tuple[dict[uuid.UUID, FacilityRef], dict[uuid.UUID, MedicineRef]]:
    """Every facility and medicine reference (small catalogues; one query each)."""
    facilities = {f.id: facility_ref(f) for f in session.scalars(select(Facility))}
    medicines = {m.id: medicine_ref(m) for m in session.scalars(select(Medicine))}
    return facilities, medicines
