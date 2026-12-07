"""M3: password hashing, tokens, login rate limiting, RBAC matrix and production secret checks."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pydantic import ValidationError

from app.algorithms.enums import Role
from app.core.config import Settings
from app.core.errors import ForbiddenError, UnauthenticatedError
from app.core.permissions import ROLE_PERMISSIONS, CurrentUser, Permission
from app.core.security import (
    JWT_ALGORITHM,
    LoginRateLimiter,
    TokenService,
    hash_password,
    verify_password,
)

SECRET = "s" * 40


def test_password_hash_roundtrip_and_rejects_wrong_or_malformed() -> None:
    hashed = hash_password("correct horse battery")
    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, "correct horse battery")
    assert not verify_password(hashed, "wrong")
    assert not verify_password("not-a-hash", "anything")


def test_token_roundtrip() -> None:
    service = TokenService(SECRET, 60)
    user_id = uuid.uuid4()
    token, expires_at = service.issue(user_id, "approver", datetime.now(UTC))
    claims = service.verify(token)
    assert claims.user_id == user_id
    assert claims.role == "approver"
    assert expires_at - datetime.now(UTC) <= timedelta(minutes=60)


def test_expired_token_is_token_expired() -> None:
    service = TokenService(SECRET, 5)
    token, _ = service.issue(uuid.uuid4(), "admin", datetime.now(UTC) - timedelta(hours=1))
    with pytest.raises(UnauthenticatedError) as exc:
        service.verify(token)
    assert exc.value.code == "TOKEN_EXPIRED"


@pytest.mark.parametrize(
    "token",
    [
        "garbage",
        jwt.encode({"sub": str(uuid.uuid4())}, SECRET, algorithm=JWT_ALGORITHM),  # missing claims
        TokenService("o" * 40, 60).issue(uuid.uuid4(), "admin", datetime.now(UTC))[0],  # wrong key
        jwt.encode({"sub": "x", "alg": "none"}, None, algorithm="none"),  # alg=none
    ],
)
def test_invalid_tokens_are_unauthenticated(token: str) -> None:
    with pytest.raises(UnauthenticatedError) as exc:
        TokenService(SECRET, 60).verify(token)
    assert exc.value.code == "UNAUTHENTICATED"


def test_rate_limiter_blocks_after_max_failures_and_resets() -> None:
    limiter = LoginRateLimiter(max_failures=3, window_seconds=300)
    for _ in range(2):
        limiter.record_failure("a|ip")
    assert not limiter.is_blocked("a|ip")
    limiter.record_failure("a|ip")
    assert limiter.is_blocked("a|ip")
    assert not limiter.is_blocked("b|ip")
    limiter.reset("a|ip")
    assert not limiter.is_blocked("a|ip")


def test_rate_limiter_window_expires() -> None:
    limiter = LoginRateLimiter(max_failures=1, window_seconds=0)
    limiter.record_failure("k")
    assert not limiter.is_blocked("k")


def test_role_matrix_key_rules() -> None:
    assert ROLE_PERMISSIONS[Role.ADMIN] == frozenset(Permission)
    assert Permission.TRANSFER_REVIEW not in ROLE_PERMISSIONS[Role.REGIONAL_COORDINATOR]
    assert Permission.TRANSFER_CREATE not in ROLE_PERMISSIONS[Role.APPROVER]
    assert Permission.AUDIT_READ not in ROLE_PERMISSIONS[Role.FACILITY_PHARMACIST]
    assert Permission.SIMULATION_RUN not in ROLE_PERMISSIONS[Role.FACILITY_PHARMACIST]
    assert Permission.BATCH_UNRECALL in ROLE_PERMISSIONS[Role.ADMIN]
    assert Permission.BATCH_UNRECALL not in ROLE_PERMISSIONS[Role.APPROVER]


def test_pharmacist_scope() -> None:
    own, other = uuid.uuid4(), uuid.uuid4()
    user = CurrentUser(uuid.uuid4(), "p@x.test", "P", Role.FACILITY_PHARMACIST, own)
    assert user.facility_scope() == frozenset({own})
    user.ensure_facility(own)
    with pytest.raises(ForbiddenError) as exc:
        user.ensure_facility(other)
    assert exc.value.code == "FACILITY_SCOPE_VIOLATION"
    with pytest.raises(ForbiddenError):
        user.require(Permission.AUDIT_READ)


def test_network_roles_are_unscoped() -> None:
    user = CurrentUser(uuid.uuid4(), "c@x.test", "C", Role.REGIONAL_COORDINATOR, None)
    assert user.facility_scope() is None
    user.ensure_facility(uuid.uuid4())


@pytest.mark.parametrize("secret", [None, "short", "replace-with-a-long-random-string"])
def test_production_requires_strong_jwt_secret(
    make_settings: Callable[..., Settings], secret: str | None
) -> None:
    with pytest.raises(ValidationError):
        make_settings(app_env="production", jwt_secret_key=secret)


def test_production_accepts_strong_secret(make_settings: Callable[..., Settings]) -> None:
    settings = make_settings(app_env="production", jwt_secret_key=SECRET)
    assert settings.jwt_secret_key is not None
