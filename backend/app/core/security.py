"""Password hashing (Argon2id) and HS256 access tokens (DECISIONS D-012, D-036).

Tokens carry only the user id and role; the user is re-loaded (and must still be active) on
every request, so deactivating a user takes effect immediately.
"""

from __future__ import annotations

import logging
import secrets
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import Settings
from app.core.errors import UnauthenticatedError

logger = logging.getLogger("medirelay.security")

_hasher = PasswordHasher()  # argon2id with the library's current recommended parameters
# Verified against when the email is unknown, so response time does not reveal accounts.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))

MIN_DEMO_PASSWORD_LENGTH = 12
JWT_ALGORITHM = "HS256"
JWT_ISSUER = "medirelay-sentinel"
JWT_AUDIENCE = "medirelay-api"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Constant-time verification; any malformed hash or mismatch returns False."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def burn_password_check(password: str) -> None:
    """Spend the same work as a real check (unknown email) without revealing anything."""
    verify_password(_DUMMY_HASH, password)


@dataclass(frozen=True, slots=True)
class TokenClaims:
    user_id: uuid.UUID
    role: str


class TokenService:
    def __init__(self, secret: str, expires_minutes: int) -> None:
        self._secret = secret
        self._expires = timedelta(minutes=expires_minutes)

    @classmethod
    def from_settings(cls, settings: Settings) -> TokenService:
        if settings.jwt_secret_key is not None:
            secret = settings.jwt_secret_key.get_secret_value()
        else:  # production is rejected earlier by Settings validation
            logger.warning("JWT_SECRET_KEY is not set; using an ephemeral per-process secret")
            secret = secrets.token_urlsafe(48)
        return cls(secret, settings.jwt_expires_minutes)

    def issue(self, user_id: uuid.UUID, role: str, now: datetime) -> tuple[str, datetime]:
        expires_at = now + self._expires
        payload = {
            "sub": str(user_id),
            "role": role,
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
        }
        return jwt.encode(payload, self._secret, algorithm=JWT_ALGORITHM), expires_at

    def verify(self, token: str) -> TokenClaims:
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[JWT_ALGORITHM],
                audience=JWT_AUDIENCE,
                issuer=JWT_ISSUER,
                options={"require": ["sub", "exp", "iat", "iss", "aud", "role"]},
            )
            return TokenClaims(user_id=uuid.UUID(str(payload["sub"])), role=str(payload["role"]))
        except jwt.ExpiredSignatureError as exc:
            raise UnauthenticatedError(
                "Your session has expired. Sign in again.", code="TOKEN_EXPIRED"
            ) from exc
        except (jwt.InvalidTokenError, ValueError) as exc:
            raise UnauthenticatedError("Authentication required.") from exc


class LoginRateLimiter:
    """In-memory sliding window of failed logins per (email, client) key (API_CONTRACT §3.2).

    Resets on process restart (documented limitation). Uses a monotonic clock.
    """

    def __init__(self, max_failures: int, window_seconds: int) -> None:
        self._max = max_failures
        self._window = window_seconds
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        entries = self._failures.setdefault(key, deque())
        while entries and now - entries[0] >= self._window:
            entries.popleft()
        return entries

    def is_blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._prune(key, time.monotonic())) >= self._max

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._prune(key, time.monotonic()).append(time.monotonic())

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
