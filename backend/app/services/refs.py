"""ORM -> contract reference shapes."""

from __future__ import annotations

from app.algorithms.enums import FacilityStatus, FacilityType, Role, StorageRequirement
from app.models import Facility, Medicine, User
from app.schemas.refs import FacilityRef, MedicineRef, UserRef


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


def user_ref(u: User) -> UserRef:
    return UserRef(id=u.id, display_name=u.display_name, role=Role(u.role.code))
