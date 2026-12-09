"""Audit log (API_CONTRACT §3.16): read-only, newest first (I5)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import false, or_, select
from sqlalchemy.sql.elements import ColumnElement

from app.algorithms.enums import ActorType
from app.api.deps import ApiAccess, DbSession, require_permission
from app.api.pagination import PageDep, count_rows
from app.core.errors import PermissionDeniedError
from app.core.permissions import SYSTEM_ADMIN_ROLE
from app.models import AuditLog
from app.schemas.dashboard import AuditLogEntry
from app.schemas.refs import Page
from app.services.audit import audit_entry

router = APIRouter(
    prefix="/audit-logs",
    tags=["audit"],
    dependencies=[require_permission("audit.read")],
)


def _lower(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    return datetime.combine(value, time.min, tzinfo=UTC)


@router.get("", response_model=Page[AuditLogEntry])
def list_audit_logs(
    session: DbSession,
    paging: PageDep,
    access: ApiAccess,
    entity_type: Annotated[str | None, Query(max_length=32)] = None,
    entity_id: uuid.UUID | None = None,
    action: Annotated[str | None, Query(max_length=64)] = None,
    actor_type: ActorType | None = None,
    from_: Annotated[datetime | date | None, Query(alias="from")] = None,
    to: datetime | date | None = None,
) -> Page[AuditLogEntry]:
    """`from`/`to` accept a date (whole UTC day, `to` inclusive) or a timestamp."""
    stmt = select(AuditLog)
    if access is None:
        raise PermissionDeniedError("An authenticated account is required.")
    if SYSTEM_ADMIN_ROLE not in access.roles:
        scope_filters: list[ColumnElement[bool]] = []
        scope_filters.extend(
            AuditLog.scope_organization_ids.contains([str(value)])
            for value in access.organization_ids
        )
        scope_filters.extend(
            AuditLog.scope_facility_ids.contains([str(value)]) for value in access.facility_ids
        )
        stmt = stmt.where(or_(*scope_filters) if scope_filters else false())
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if actor_type is not None:
        stmt = stmt.where(AuditLog.actor_type == actor_type.value)
    if from_ is not None:
        stmt = stmt.where(AuditLog.created_at >= _lower(from_))
    if to is not None:
        if isinstance(to, datetime):
            stmt = stmt.where(AuditLog.created_at <= _lower(to))
        else:
            stmt = stmt.where(AuditLog.created_at < _lower(to) + timedelta(days=1))
    stmt = stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    total = count_rows(session, stmt)
    rows = session.scalars(stmt.offset(paging.offset).limit(paging.page_size))
    return Page[AuditLogEntry](
        items=[audit_entry(r) for r in rows],
        total=total,
        page=paging.page,
        page_size=paging.page_size,
    )
