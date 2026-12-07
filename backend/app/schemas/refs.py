"""Shared reference shapes, pagination and the explainability meta (API_CONTRACT §1.2, §1.3)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Generic, TypeVar

from pydantic import Field

from app.algorithms.enums import FacilityStatus, FacilityType, Role, StorageRequirement
from app.schemas.common import ApiModel

T = TypeVar("T")

PAGE_SIZE_DEFAULT = 25
PAGE_SIZE_MAX = 100


class Page(ApiModel, Generic[T]):  # noqa: UP046 - pydantic generic model
    items: list[T]
    total: int
    page: int
    page_size: int


class FacilityRef(ApiModel):
    id: uuid.UUID
    code: str
    name: str
    facility_type: FacilityType
    status: FacilityStatus


class MedicineRef(ApiModel):
    id: uuid.UUID
    code: str
    name: str
    strength: str
    dosage_form: str
    route: str
    base_unit: str
    storage_requirement: StorageRequirement


class UserRef(ApiModel):
    id: uuid.UUID
    display_name: str
    role: Role


class RiskCounts(ApiModel):
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    unknown: int = 0


class WarningItem(ApiModel):
    code: str
    message: str


class AnalyticsMeta(ApiModel):
    as_of: date
    algorithm_version: str
    policy: dict[str, float | int | str | bool]
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    warnings: list[WarningItem] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
