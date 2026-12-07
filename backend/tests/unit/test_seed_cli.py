"""The seed CLI refuses to run outside APP_MODE=demo or in production (D-044)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

import scripts.seed_demo_data as seed_cli
from app.core.config import Settings


@pytest.mark.parametrize(
    "overrides",
    [{"app_mode": "readonly"}, {"app_env": "production"}],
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
    assert capsys.readouterr().err.startswith("Refusing to seed")
