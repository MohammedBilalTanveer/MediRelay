"""Authenticated actor context used for simulated operational attribution."""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass

from app.core.errors import ConflictError

logger = logging.getLogger("medirelay.security")


@dataclass(frozen=True, slots=True)
class ActorContext:
    user_id: uuid.UUID
    display_name: str
    role_code: str
    organization_ids: frozenset[uuid.UUID]
    facility_ids: frozenset[uuid.UUID]

    @property
    def label(self) -> str:
        name = re.sub(r"[\x00-\x1f\x7f]+", " ", self.display_name).strip()
        label = f"{name or 'Authenticated operator'} - {self.role_code} - simulated"
        return label[:64]


def require_independent_reviewer(
    creator_user_id: uuid.UUID | None,
    actor: ActorContext,
    resource_label: str,
) -> None:
    if creator_user_id is None or creator_user_id == actor.user_id:
        logger.warning(
            "separation_of_duties_denied actor_user_id=%s creator_user_id=%s resource=%s",
            actor.user_id,
            creator_user_id or "unknown",
            resource_label,
        )
        raise ConflictError(
            f"A different authenticated operator must review this {resource_label}.",
            code="SEPARATION_OF_DUTIES",
        )
