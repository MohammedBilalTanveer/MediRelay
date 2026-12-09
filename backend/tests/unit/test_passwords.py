"""Password policy and Argon2id hashing unit tests."""

from __future__ import annotations

from app.core.passwords import hash_password, normalize_email, validate_password, verify_password


def test_normalize_email() -> None:
    assert normalize_email("  User.Name@Example.COM  ") == "user.name@example.com"


def test_password_policy_rejects_short_password() -> None:
    assert validate_password("Short1!") is not None


def test_password_policy_accepts_long_passphrase() -> None:
    assert validate_password("A long secure passphrase 2026") is None


def test_argon2id_hash_verifies_and_changes() -> None:
    password = "A secure unique passphrase"
    hashed = hash_password(password)
    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, password)
    assert not verify_password(hashed, "A different passphrase")
