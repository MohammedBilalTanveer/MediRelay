"""Basic signup, login, logout and server-side session API."""

from __future__ import annotations

import hashlib
import logging
import uuid

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AuthenticatedContextDep, DbSession, require_session_cookie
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
logger = logging.getLogger("medirelay.auth")


def _settings(request: Request) -> Settings:
    settings = request.app.state.settings
    if not isinstance(settings, Settings):
        raise RuntimeError("Application settings are not initialized")
    return settings


def _client_reference(request: Request) -> str:
    client_ip = request.client.host if request.client else "unknown"
    return hashlib.sha256(client_ip.encode("utf-8")).hexdigest()[:16]


def _set_csrf_cookie(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=token,
        max_age=settings.session_absolute_timeout_hours * 3600,
        httponly=False,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/",
    )


def _csrf_for_session(
    context: AuthenticatedContextDep,
    request: Request,
    response: Response,
    db: DbSession,
) -> str:
    settings = _settings(request)
    token = request.cookies.get(settings.csrf_cookie_name)
    if token is None or secure_hash(token) != context.session.hashed_csrf_token:
        token = csrf_token()
        context.session.hashed_csrf_token = secure_hash(token)
        _set_csrf_cookie(response, settings, token)
        db.commit()
    return token


def _require_password_changed(context: AuthenticatedContextDep) -> None:
    if context.user.must_change_password:
        raise ForbiddenError("Change the temporary password before managing sessions.")


@router.post("/signup", status_code=202)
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
        logger.info(
            "signup_request accepted user_id=%s",
            user.id if user is not None else "existing_or_duplicate",
        )
    except ValueError as exc:
        raise ConflictError(str(exc), code="VALIDATION_ERROR") from exc
    except IntegrityError:
        db.rollback()
        logger.info("signup_request accepted user_id=existing_or_duplicate")
    return {"status": "request_received"}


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
        logger.warning("login_rate_limited client_ref=%s", _client_reference(request))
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
    _set_csrf_cookie(response, settings, raw_csrf_token)
    logger.info("login_session_created user_id=%s", user.id)
    return me(db, user, raw_csrf_token)


@router.post("/logout", dependencies=[Depends(require_session_cookie)])
def logout(
    context: AuthenticatedContextDep,
    db: DbSession,
    request: Request,
    response: Response,
) -> dict[str, bool]:
    validate_csrf(request, _settings(request), context.session)
    revoke_session(db, context.session)
    db.commit()
    logger.info("logout user_id=%s session_id=%s", context.user.id, context.session.id)
    settings = _settings(request)
    response.delete_cookie(
        key=settings.session_cookie_name,
        samesite="lax",
        secure=settings.app_env == "production",
        httponly=True,
        path="/",
    )
    response.delete_cookie(
        settings.csrf_cookie_name,
        samesite="lax",
        secure=settings.app_env == "production",
        httponly=False,
        path="/",
    )
    return {"ok": True}


@router.get(
    "/me",
    response_model=AuthMeResponse,
    dependencies=[Depends(require_session_cookie)],
)
def auth_me(
    context: AuthenticatedContextDep,
    db: DbSession,
    request: Request,
    response: Response,
) -> AuthMeResponse:
    return me(db, context.user, _csrf_for_session(context, request, response, db))


@router.get("/csrf", dependencies=[Depends(require_session_cookie)])
def auth_csrf(
    context: AuthenticatedContextDep,
    db: DbSession,
    request: Request,
    response: Response,
) -> dict[str, str]:
    return {"csrf_token": _csrf_for_session(context, request, response, db)}


@router.post("/change-password", dependencies=[Depends(require_session_cookie)])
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
    logger.info("password_changed user_id=%s", context.user.id)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_id,
        max_age=settings.session_absolute_timeout_hours * 3600,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/",
    )
    _set_csrf_cookie(response, settings, raw_csrf_token)
    response.headers["X-CSRF-Token"] = raw_csrf_token
    return {"ok": True}


@router.get(
    "/sessions",
    response_model=AuthSessionListResponse,
    dependencies=[Depends(require_session_cookie)],
)
def auth_sessions(
    context: AuthenticatedContextDep,
    db: DbSession,
) -> AuthSessionListResponse:
    _require_password_changed(context)
    return AuthSessionListResponse(items=session_items(db, context.user, context.session.id))


@router.delete("/sessions/{session_id}", dependencies=[Depends(require_session_cookie)])
def revoke_account_session(
    session_id: uuid.UUID,
    context: AuthenticatedContextDep,
    db: DbSession,
    request: Request,
) -> dict[str, bool]:
    _require_password_changed(context)
    validate_csrf(request, _settings(request), context.session)
    record = db.get(SessionModel, session_id)
    if record is None or record.user_id != context.user.id:
        raise ForbiddenError("This session cannot be revoked.")
    if record.revoked_at is None:
        revoke_session(db, record)
    db.commit()
    logger.info("session_revoked user_id=%s session_id=%s", context.user.id, record.id)
    return {"ok": True}
