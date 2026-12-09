"""Authentication and account-management API schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.common import ApiModel


class SignupRequest(ApiModel):
    display_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=15, max_length=1024)
    password_confirmation: str = Field(min_length=15, max_length=1024)

    @field_validator("email")
    @classmethod
    def _email_shape(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
            raise ValueError("A valid email identifier is required.")
        return normalized


class LoginRequest(ApiModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=1024)

    @field_validator("email")
    @classmethod
    def _email_shape(cls, value: str) -> str:
        return value.strip().lower()


class ChangePasswordRequest(ApiModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=15, max_length=1024)


class AuthUser(ApiModel):
    id: UUID
    email: str
    display_name: str
    status: str
    must_change_password: bool
    organization_ids: list[UUID]
    facility_ids: list[UUID]
    roles: list[str]
    permissions: list[str]


class AuthMeResponse(ApiModel):
    user: AuthUser
    csrf_token: str


class AuthSessionOut(ApiModel):
    id: UUID
    is_current: bool
    created_at: datetime
    last_seen_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    user_agent_summary: str | None


class AuthSessionListResponse(ApiModel):
    items: list[AuthSessionOut]
