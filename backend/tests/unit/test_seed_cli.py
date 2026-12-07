"""The seed CLI refuses to run outside demo mode or without a strong demo password."""

from __future__ import annotations

from collections.abc import Callable

import pytest

import scripts.seed_demo_data as seed_cli
from app.core.config import Settings


@pytest.mark.parametrize(
    "overrides",
    [
        {"demo_mode": False, "demo_user_password": "a-long-enough-password"},
        {
            "app_env": "production",
            "demo_user_password": "a-long-enough-password",
            "jwt_secret_key": "j" * 40,
        },
        {"demo_user_password": None},
        {"demo_user_password": ""},
        {"demo_user_password": "short"},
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
    assert seed_cli.main() == 2
    err = capsys.readouterr().err
    assert err.startswith("Refusing to seed")
    assert "a-long-enough-password" not in err
