"""Opaque server-side session and secure cookie helpers."""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.identity import Session as SessionModel
from app.models.identity import User


def session_id_token() -> str:
    return secrets.token_urlsafe(32)


def csrf_token() -> str:
    return secrets.token_urlsafe(32)


def secure_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def create_session(
    session: Session,
    settings: Settings,
    user: User,
    *,
    ip_metadata: str | None,
    user_agent_summary: str | None,
) -> tuple[str, str, SessionModel]:
    now = datetime.now(UTC)
    raw_session_id = session_id_token()
    raw_csrf_token = csrf_token()
    record = SessionModel(
        user_id=user.id,
        hashed_session_id=secure_hash(raw_session_id),
        hashed_csrf_token=secure_hash(raw_csrf_token),
        last_seen_at=now,
        idle_expires_at=now + timedelta(minutes=settings.session_idle_timeout_minutes),
        absolute_expires_at=now + timedelta(hours=settings.session_absolute_timeout_hours),
        ip_metadata=ip_metadata,
        user_agent_summary=user_agent_summary,
    )
    session.add(record)
    session.flush()
    return raw_session_id, raw_csrf_token, record


def revoke_session(record: SessionModel) -> None:
    """Mark the session revoked; the caller commits."""
    record.revoked_at = datetime.now(UTC)


def rotate_session(
    session: Session,
    settings: Settings,
    old_record: SessionModel,
    *,
    ip_metadata: str | None,
    user_agent_summary: str | None,
) -> tuple[str, str, SessionModel]:
    old_record.revoked_at = datetime.now(UTC)
    session.flush()
    user = session.get(User, old_record.user_id)
    if user is None:
        raise RuntimeError("Session user is missing")
    return create_session(
        session,
        settings,
        user,
        ip_metadata=ip_metadata,
        user_agent_summary=user_agent_summary,
    )
