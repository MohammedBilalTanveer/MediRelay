"""The seed CLI refuses to run outside APP_MODE=demo or in production (D-044)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

import scripts.seed_demo_data as seed_cli
from app.core.config import Settings


@pytest.mark.parametrize(
    "overrides",
    [
        {"app_mode": "readonly"},
        {"app_env": "production", "app_mode": "readonly"},
        {"app_data_mode": "live", "app_mode": "live"},
    ],
)
def test_seed_refuses_unsafe_configuration(
    monkeypatch: pytest.MonkeyPatch,
    make_settings: Callable[..., Settings],
    capsys: pytest.CaptureFixture[str],
    overrides: dict[str, object],
) -> None:
    settings = make_settings(**overrides)
    monkeypatch.setattr(seed_cli, "get_settings", lambda: settings)

    def _never(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("must not touch the database")

    monkeypatch.setattr(seed_cli, "load_seed", _never)
    assert seed_cli.main([]) == 2
    assert capsys.readouterr().err.startswith("Refusing to seed")


def test_readonly_never_seeds(
    monkeypatch: pytest.MonkeyPatch,
    make_settings: Callable[..., Settings],
    capsys: pytest.CaptureFixture[str],
) -> None:
    def _never(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("must not touch the database")

    readonly = make_settings(app_env="production", app_mode="readonly", app_data_mode="synthetic")
    monkeypatch.setattr(seed_cli, "get_settings", lambda: readonly)
    assert seed_cli.main(["--if-empty"]) == 2
    assert "APP_MODE" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("postgres://h:5432/db", "postgresql+psycopg://h:5432/db"),
        ("postgresql://h/db", "postgresql+psycopg://h/db"),
        ("postgresql+psycopg://h/db", "postgresql+psycopg://h/db"),
    ],
)
def test_database_url_uses_psycopg_driver(
    make_settings: Callable[..., Settings], raw: str, expected: str
) -> None:
    assert make_settings(database_url=raw).database_url == expected
