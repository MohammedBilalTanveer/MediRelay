"""Append-only audit writes (I5, PW6). Rows are added to the caller's transaction."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.enums import ActorType
from app.core.actors import ActorContext
from app.core.clock import Clock
from app.core.demo import DEMO_OPERATOR_LABEL
from app.models import AuditLog, Facility
from app.schemas.dashboard import AuditLogEntry


def write_audit(
    session: Session,
    clock: Clock,
    *,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None,
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
    reason: str | None = None,
    actor: ActorContext | None = None,
    actor_type: ActorType = ActorType.DEMO_OPERATOR,
    actor_label: str = DEMO_OPERATOR_LABEL,
    scope_organization_ids: Collection[uuid.UUID] | None = None,
    scope_facility_ids: Collection[uuid.UUID] | None = None,
) -> AuditLog:
    """Add one audit row. Timestamps are strictly increasing per session so order is stable."""
    ts = clock.now()
    last = session.info.get("audit_ts")
    if last is not None and ts <= last:
        ts = last + timedelta(microseconds=1)
    session.info["audit_ts"] = ts
    resolved_facility_ids = (
        scope_facility_ids
        if scope_facility_ids is not None
        else actor.facility_ids
        if actor is not None
        else ()
    )
    resolved_organization_ids = (
        scope_organization_ids
        if scope_organization_ids is not None
        else actor.organization_ids
        if actor is not None
        else ()
    )
    if not resolved_organization_ids and resolved_facility_ids:
        resolved_organization_ids = set(
            session.scalars(
                select(Facility.organization_id).where(Facility.id.in_(resolved_facility_ids))
            )
        )
    row = AuditLog(
        id=uuid.uuid4(),
        created_at=ts,
        actor_type=actor_type.value,
        actor_label=actor.label if actor is not None else actor_label,
        actor_user_id=actor.user_id if actor is not None else None,
        actor_role_code=actor.role_code if actor is not None else None,
        scope_organization_ids=sorted(str(value) for value in resolved_organization_ids),
        scope_facility_ids=sorted(str(value) for value in resolved_facility_ids),
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before_state=before,
        after_state=after,
        reason=reason,
    )
    session.add(row)
    return row


def audit_entry(row: AuditLog) -> AuditLogEntry:
    return AuditLogEntry(
        id=row.id,
        actor_type=ActorType(row.actor_type),
        actor_label=row.actor_label,
        actor_user_id=row.actor_user_id,
        actor_role_code=row.actor_role_code,
        scope_organization_ids=[uuid.UUID(value) for value in row.scope_organization_ids],
        scope_facility_ids=[uuid.UUID(value) for value in row.scope_facility_ids],
        action=row.action,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        before_state=row.before_state,
        after_state=row.after_state,
        reason=row.reason,
        created_at=row.created_at,
    )
