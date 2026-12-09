"""Shared fixtures. Unit tests never read the developer's .env (`_env_file=None`)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

import pytest

from app.core.config import Settings

BUSINESS_DATE = date(2026, 12, 7)


@pytest.fixture
def make_settings() -> Callable[..., Settings]:
    def _make(**overrides: Any) -> Settings:
        values: dict[str, Any] = {
            "app_env": "test",
            "app_mode": "demo",
            "app_data_mode": "synthetic",
            "app_business_date": BUSINESS_DATE,
            "database_url": "postgresql+psycopg://unused@127.0.0.1:1/unused",
            "cors_origins": ["http://localhost:5173"],
        }
        values.update(overrides)
        return Settings(_env_file=None, **values)  # type: ignore[call-arg]

    return _make
