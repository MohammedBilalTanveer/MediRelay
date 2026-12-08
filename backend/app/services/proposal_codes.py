"""Shared proposal-code allocation primitive."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import InstrumentedAttribute, Session


def next_proposal_code(
    session: Session,
    *,
    prefix: str,
    advisory_lock_id: int,
    code_column: InstrumentedAttribute[str],
) -> str:
    session.execute(select(func.pg_advisory_xact_lock(advisory_lock_id)))
    last = session.scalar(select(func.max(code_column)).where(code_column.like(f"{prefix}%")))
    sequence = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{sequence:04d}"
