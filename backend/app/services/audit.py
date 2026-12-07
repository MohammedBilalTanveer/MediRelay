"""Append-only audit writes (I5, PW6). Rows are added to the caller's transaction."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.algorithms.enums import ActorType
from app.core.clock import Clock
from app.core.demo import DEMO_OPERATOR_LABEL
from app.models import AuditLog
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
    actor_type: ActorType = ActorType.DEMO_OPERATOR,
    actor_label: str = DEMO_OPERATOR_LABEL,
) -> AuditLog:
    """Add one audit row. Timestamps are strictly increasing per session so order is stable."""
    ts = clock.now()
    last = session.info.get("audit_ts")
    if last is not None and ts <= last:
        ts = last + timedelta(microseconds=1)
    session.info["audit_ts"] = ts
    row = AuditLog(
        id=uuid.uuid4(),
        created_at=ts,
        actor_type=actor_type.value,
        actor_label=actor_label,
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
        action=row.action,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        before_state=row.before_state,
        after_state=row.after_state,
        reason=row.reason,
        created_at=row.created_at,
    )
