"""APP_ENV, APP_DATA_MODE and APP_MODE startup-boundary tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.mark.parametrize(
    ("data_mode", "workflow_mode"),
    [
        ("synthetic", "demo"),
        ("synthetic", "readonly"),
        ("live", "live"),
        ("live", "readonly"),
    ],
)
def test_safe_mode_combinations(
    data_mode: str,
    workflow_mode: str,
) -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        app_data_mode=data_mode,
        app_mode=workflow_mode,
    )
    assert settings.app_data_mode == data_mode
    assert settings.app_mode == workflow_mode


@pytest.mark.parametrize(
    ("data_mode", "workflow_mode"),
    [
        ("synthetic", "live"),
        ("live", "demo"),
    ],
)
def test_unsafe_mode_combinations_rejected(
    data_mode: str,
    workflow_mode: str,
) -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            app_data_mode=data_mode,
            app_mode=workflow_mode,
        )


def test_live_mode_disallows_demo_seed_reset() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            app_data_mode="live",
            app_mode="live",
            demo_seed_on_start=True,
        )
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            app_data_mode="live",
            app_mode="live",
            demo_reset_enabled=True,
        )


def test_csrf_origin_wildcard_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, csrf_trusted_origins=["*"])


def test_live_production_requires_explicit_secure_origins_and_database() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            app_data_mode="live",
            app_mode="live",
        )
    settings = Settings(
        _env_file=None,
        app_env="production",
        app_data_mode="live",
        app_mode="live",
        database_url="postgresql+psycopg://db-host/medirelay_live",
        cors_origins=["https://app.example.test"],
        csrf_trusted_origins=["https://app.example.test"],
    )
    assert settings.app_data_mode == "live"


@pytest.mark.parametrize("database_name", ["medirelay_demo", "medirelay_test"])
def test_live_production_rejects_demo_and_test_database_names(database_name: str) -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            app_data_mode="live",
            app_mode="live",
            database_url=f"postgresql+psycopg://db-host/{database_name}",
            cors_origins=["https://app.example.test"],
            csrf_trusted_origins=["https://app.example.test"],
        )
