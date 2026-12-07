"""Auth shapes (API_CONTRACT §3.2)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.algorithms.enums import Role
from app.schemas.common import ApiModel
from app.schemas.refs import FacilityRef


class LoginRequest(ApiModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class CurrentUserResponse(ApiModel):
    id: uuid.UUID
    email: str
    display_name: str
    role: Role
    facility: FacilityRef | None
    permissions: list[str]


class LoginResponse(ApiModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - OAuth2 token type, not a secret
    expires_at: datetime
    user: CurrentUserResponse
