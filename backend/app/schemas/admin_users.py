"""Administrator user-lifecycle API contracts."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.common import ApiModel


class AdminUserOut(ApiModel):
    id: uuid.UUID
    email: str
    display_name: str
    status: str
    must_change_password: bool
    last_login_at: datetime | None
    created_at: datetime
    role_code: str | None
    role_organization_id: uuid.UUID | None
    role_facility_id: uuid.UUID | None
    organization_ids: list[uuid.UUID]
    facility_ids: list[uuid.UUID]


class AdminOrganizationOption(ApiModel):
    id: uuid.UUID
    code: str
    name: str


class AdminFacilityOption(ApiModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    code: str
    name: str


class AdminAccessOptions(ApiModel):
    role_codes: list[str]
    organizations: list[AdminOrganizationOption]
    facilities: list[AdminFacilityOption]


class AdminReason(ApiModel):
    reason: str = Field(min_length=3, max_length=500)


class AdminRoleAssignment(AdminReason):
    role_code: str = Field(min_length=1, max_length=32)
    organization_id: uuid.UUID | None = None
    facility_id: uuid.UUID | None = None
    facility_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)


class AdminMembershipBody(AdminReason):
    facility_id: uuid.UUID


class AdminPasswordResetOut(ApiModel):
    temporary_password: str
    must_change_password: bool
