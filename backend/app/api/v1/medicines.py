"""Medicines catalogue (API_CONTRACT §3.5). Catalogue data is network-wide for every role."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import or_, select

from app.algorithms.enums import StorageRequirement
from app.api.deps import CurrentUserDep, DbSession
from app.api.pagination import PageDep, count_rows
from app.core.errors import NotFoundError
from app.core.permissions import Permission
from app.models import Medicine as MedicineRow
from app.schemas.inventory import Medicine
from app.schemas.refs import Page
from app.services.refs import medicine_ref

router = APIRouter(prefix="/medicines", tags=["medicines"])


def _medicine(m: MedicineRow) -> Medicine:
    return Medicine(
        **medicine_ref(m).model_dump(),
        active_ingredient=m.active_ingredient,
        units_per_pack=m.units_per_pack,
        is_active=m.is_active,
    )


@router.get("", response_model=Page[Medicine])
def list_medicines(
    current: CurrentUserDep,
    session: DbSession,
    paging: PageDep,
    search: Annotated[str | None, Query(max_length=100)] = None,
    is_active: bool | None = None,
    storage_requirement: StorageRequirement | None = None,
) -> Page[Medicine]:
    current.require(Permission.NETWORK_READ)
    stmt = select(MedicineRow).order_by(MedicineRow.code)
    if search:
        stmt = stmt.where(
            or_(
                MedicineRow.name.icontains(search, autoescape=True),
                MedicineRow.code.icontains(search, autoescape=True),
                MedicineRow.active_ingredient.icontains(search, autoescape=True),
            )
        )
    if is_active is not None:
        stmt = stmt.where(MedicineRow.is_active.is_(is_active))
    if storage_requirement is not None:
        stmt = stmt.where(MedicineRow.storage_requirement == storage_requirement.value)
    total = count_rows(session, stmt)
    rows = session.scalars(stmt.offset(paging.offset).limit(paging.page_size))
    return Page[Medicine](
        items=[_medicine(m) for m in rows],
        total=total,
        page=paging.page,
        page_size=paging.page_size,
    )


@router.get("/{medicine_id}", response_model=Medicine)
def get_medicine(medicine_id: uuid.UUID, current: CurrentUserDep, session: DbSession) -> Medicine:
    current.require(Permission.NETWORK_READ)
    medicine = session.get(MedicineRow, medicine_id)
    if medicine is None:
        raise NotFoundError("Medicine not found.")
    return _medicine(medicine)
