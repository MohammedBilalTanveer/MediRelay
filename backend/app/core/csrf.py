"""Session-bound CSRF token and Origin validation."""

from __future__ import annotations

import hmac

from fastapi import Request

from app.core.config import Settings
from app.core.errors import ForbiddenError
from app.core.sessions import secure_hash
from app.models.identity import Session as SessionModel


class CsrfValidationError(ForbiddenError):
    default_code = "CSRF_VALIDATION_FAILED"


def validate_csrf(
    request: Request,
    settings: Settings,
    session_record: SessionModel,
) -> None:
    if request.method.upper() in {"GET", "HEAD", "OPTIONS"}:
        return
    origin = request.headers.get("origin")
    if origin is not None:
        normalized_origin = origin.rstrip("/")
        trusted = {trusted_origin.rstrip("/") for trusted_origin in settings.csrf_trusted_origins}
        if normalized_origin not in trusted:
            raise CsrfValidationError("The request origin is not trusted.")
    token = request.headers.get("x-csrf-token")
    if not token or not hmac.compare_digest(secure_hash(token), session_record.hashed_csrf_token):
        raise CsrfValidationError("A valid CSRF token is required.")
