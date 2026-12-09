"""Basic signup, login, logout and server-side session API."""

from __future__ import annotations

import hashlib
import uuid

from fastapi import APIRouter, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AuthenticatedContextDep, DbSession
from app.api.rate_limit import SlidingWindowRateLimiter
from app.core.config import Settings
from app.core.csrf import validate_csrf
from app.core.errors import (
    AuthenticationRequiredError,
    ConflictError,
    ForbiddenError,
    RateLimitedError,
)
from app.core.passwords import normalize_email
from app.core.sessions import create_session, csrf_token, revoke_session, secure_hash
from app.models.identity import Session as SessionModel
from app.schemas.auth import (
    AuthMeResponse,
    AuthSessionListResponse,
    ChangePasswordRequest,
    LoginRequest,
    SignupRequest,
)
from app.services.auth import authenticate, change_password, me, session_items, signup

router = APIRouter(prefix="/auth", tags=["auth"])


def _settings(request: Request) -> Settings:
    settings = request.app.state.settings
    if not isinstance(settings, Settings):
        raise RuntimeError("Application settings are not initialized")
    return settings


@router.post("/signup")
def signup_account(body: SignupRequest, db: DbSession, request: Request) -> dict[str, str]:
    try:
        user = signup(
            db,
            body.display_name,
            body.email,
            body.password,
            body.password_confirmation,
        )
        db.commit()
    except ValueError as exc:
        raise ConflictError(str(exc), code="VALIDATION_ERROR") from exc
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "An account is already registered with this email.",
            code="VALIDATION_ERROR",
        ) from exc
    return {"status": "pending_approval", "user_id": str(user.id)}


@router.post("/login", response_model=AuthMeResponse)
def login(
    body: LoginRequest,
    db: DbSession,
    request: Request,
    response: Response,
) -> AuthMeResponse:
    limiter = request.app.state.auth_login_rate_limiter
    if not isinstance(limiter, SlidingWindowRateLimiter):
        raise RuntimeError("Authentication rate limiter is not initialized")
    client_ip = request.client.host if request.client else "unknown"
    email_digest = hashlib.sha256(normalize_email(body.email).encode("utf-8")).hexdigest()
    if not limiter.allow(f"{client_ip}:{email_digest}"):
        settings = _settings(request)
        raise RateLimitedError(
            "Too many sign-in attempts; try again later.",
            details={
                "limit": settings.auth_login_limit,
                "window_seconds": settings.auth_login_window_seconds,
            },
        )
    user = authenticate(db, body.email, body.password)
    if user is None:
        db.rollback()
        raise AuthenticationRequiredError(
            "Email or password is incorrect.",
            code="INVALID_CREDENTIALS",
        )
    settings = _settings(request)
    ip_metadata = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    raw_session_id, raw_csrf_token, _ = create_session(
        db,
        settings,
        user,
        ip_metadata=ip_metadata,
        user_agent_summary=user_agent[:255] if user_agent else None,
    )
    db.commit()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_id,
        max_age=settings.session_absolute_timeout_hours * 3600,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/",
    )
    return me(db, user, raw_csrf_token)


@router.post("/logout")
def logout(
    context: AuthenticatedContextDep,
    db: DbSession,
    request: Request,
    response: Response,
) -> dict[str, bool]:
    validate_csrf(request, _settings(request), context.session)
    revoke_session(db, context.session)
    db.commit()
    settings = _settings(request)
    response.delete_cookie(
        key=settings.session_cookie_name,
        samesite="lax",
        secure=settings.app_env == "production",
        httponly=True,
        path="/",
    )
    return {"ok": True}


@router.get("/me", response_model=AuthMeResponse)
def auth_me(context: AuthenticatedContextDep, db: DbSession) -> AuthMeResponse:
    raw_csrf = csrf_token()
    context.session.hashed_csrf_token = secure_hash(raw_csrf)
    db.commit()
    return me(db, context.user, raw_csrf)


@router.get("/csrf")
def auth_csrf(
    context: AuthenticatedContextDep,
    db: DbSession,
) -> dict[str, str]:
    raw_csrf = csrf_token()
    context.session.hashed_csrf_token = secure_hash(raw_csrf)
    db.commit()
    return {"csrf_token": raw_csrf}


@router.post("/change-password")
def change_account_password(
    body: ChangePasswordRequest,
    context: AuthenticatedContextDep,
    db: DbSession,
    request: Request,
    response: Response,
) -> dict[str, bool]:
    validate_csrf(request, _settings(request), context.session)
    try:
        change_password(
            db,
            context.user,
            body.current_password,
            body.new_password,
        )
    except ValueError as exc:
        raise ConflictError(str(exc), code="VALIDATION_ERROR") from exc

    for record in db.scalars(select(SessionModel).where(SessionModel.user_id == context.user.id)):
        revoke_session(db, record)
    settings = _settings(request)
    ip_metadata = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    raw_session_id, raw_csrf_token, _ = create_session(
        db,
        settings,
        context.user,
        ip_metadata=ip_metadata,
        user_agent_summary=user_agent[:255] if user_agent else None,
    )
    db.commit()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_id,
        max_age=settings.session_absolute_timeout_hours * 3600,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/",
    )
    response.headers["X-CSRF-Token"] = raw_csrf_token
    return {"ok": True}


@router.get("/sessions", response_model=AuthSessionListResponse)
def auth_sessions(
    context: AuthenticatedContextDep,
    db: DbSession,
) -> AuthSessionListResponse:
    return AuthSessionListResponse(items=session_items(db, context.user))


@router.delete("/sessions/{session_id}")
def revoke_account_session(
    session_id: uuid.UUID,
    context: AuthenticatedContextDep,
    db: DbSession,
    request: Request,
) -> dict[str, bool]:
    validate_csrf(request, _settings(request), context.session)
    record = db.get(SessionModel, session_id)
    if record is None or record.user_id != context.user.id:
        raise ForbiddenError("This session cannot be revoked.")
    if record.revoked_at is None:
        revoke_session(db, record)
    db.commit()
    return {"ok": True}
