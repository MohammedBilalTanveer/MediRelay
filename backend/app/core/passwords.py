"""Argon2id password hashing and password-policy helpers."""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_PASSWORD_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
)
_DUMMY_PASSWORD_HASH = _PASSWORD_HASHER.hash("MediRelay dummy unknown-account password")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_password(password: str) -> str | None:
    if len(password) < 15:
        return "Password must be at least 15 characters."
    if len(password) > 1024:
        return "Password is too long."
    return None


def hash_password(password: str) -> str:
    return _PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def dummy_password_verify(password: str) -> bool:
    verify_password(_DUMMY_PASSWORD_HASH, password)
    return False
