"""Client address resolution for rate limits and session metadata (D-076)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.client_identity import UNKNOWN_CLIENT, resolve_client_ip
from app.api.rate_limit import RateLimiter, SlidingWindowRateLimiter
from app.core.config import Settings
from app.main import create_app


def _scope(peer: str | None, *forwarded: str) -> dict[str, Any]:
    return {
        "type": "http",
        "client": (peer, 50000) if peer is not None else None,
        "headers": [(b"x-forwarded-for", value.encode()) for value in forwarded],
    }


def test_peer_address_is_used_when_no_proxy_is_trusted() -> None:
    scope = _scope("10.0.0.7", "203.0.113.9")
    assert resolve_client_ip(scope, 0) == "10.0.0.7"


def test_forwarded_header_from_a_public_peer_is_ignored() -> None:
    scope = _scope("8.8.4.4", "203.0.113.9")
    assert resolve_client_ip(scope, 1) == "8.8.4.4"


def test_trusted_proxy_entry_is_used_and_client_supplied_entries_are_not() -> None:
    # The client forged "1.2.3.4"; the trusted proxy appended the real address last.
    scope = _scope("10.0.0.7", "1.2.3.4, 203.0.113.9")
    assert resolve_client_ip(scope, 1) == "203.0.113.9"


def test_two_trusted_hops_select_the_second_entry_from_the_right() -> None:
    scope = _scope("127.0.0.1", "1.2.3.4", "203.0.113.9, 10.0.0.8")
    assert resolve_client_ip(scope, 2) == "203.0.113.9"


@pytest.mark.parametrize(
    "forwarded",
    [(), ("",), ("not-an-address",), ("203.0.113.9",)],
)
def test_missing_short_or_invalid_forwarded_values_fall_back_to_the_peer(
    forwarded: tuple[str, ...],
) -> None:
    hops = 2 if forwarded == ("203.0.113.9",) else 1
    assert resolve_client_ip(_scope("10.0.0.7", *forwarded), hops) == "10.0.0.7"


def test_ipv6_forwarded_address_is_normalised() -> None:
    scope = _scope("::1", "2001:DB8::0001")
    assert resolve_client_ip(scope, 1) == "2001:db8::1"


def test_missing_peer_is_reported_as_unknown() -> None:
    assert resolve_client_ip(_scope(None, "203.0.113.9"), 1) == UNKNOWN_CLIENT


def test_trusted_proxy_hops_are_bounded(make_settings: Callable[..., Settings]) -> None:
    assert make_settings().trusted_proxy_hops == 0
    assert make_settings(trusted_proxy_hops=1).trusted_proxy_hops == 1
    with pytest.raises(ValueError):
        make_settings(trusted_proxy_hops=4)
    with pytest.raises(ValueError):
        make_settings(trusted_proxy_hops=-1)


def _limited_app(settings: Settings) -> FastAPI:
    app = create_app(settings, database=_HealthyDatabase())  # type: ignore[arg-type]
    app.state.public_mutation_rate_limiter.max_requests = 1

    @app.post("/api/v1/__test/mutate")
    def mutate() -> dict[str, bool]:
        return {"ok": True}

    return app


class _HealthyDatabase:
    def ping(self) -> bool:
        return True

    def dispose(self) -> None:
        pass


def test_mutation_budget_is_per_forwarded_client_behind_a_trusted_proxy(
    make_settings: Callable[..., Settings],
) -> None:
    app = _limited_app(make_settings(app_env="development", trusted_proxy_hops=1))
    proxy = TestClient(app, client=("10.0.0.7", 50000))

    first = proxy.post("/api/v1/__test/mutate", headers={"X-Forwarded-For": "203.0.113.1"})
    second = proxy.post("/api/v1/__test/mutate", headers={"X-Forwarded-For": "203.0.113.2"})
    repeat = proxy.post("/api/v1/__test/mutate", headers={"X-Forwarded-For": "203.0.113.1"})
    forged = proxy.post(
        "/api/v1/__test/mutate", headers={"X-Forwarded-For": "198.51.100.1, 203.0.113.1"}
    )

    assert (first.status_code, second.status_code) == (200, 200)
    assert repeat.status_code == 429
    assert forged.status_code == 429


def test_direct_clients_cannot_rotate_forwarded_headers_to_escape_the_budget(
    make_settings: Callable[..., Settings],
) -> None:
    app = _limited_app(make_settings(app_env="development", trusted_proxy_hops=1))
    direct = TestClient(app, client=("8.8.4.4", 50000))

    assert (
        direct.post("/api/v1/__test/mutate", headers={"X-Forwarded-For": "203.0.113.1"}).status_code
        == 200
    )
    assert (
        direct.post("/api/v1/__test/mutate", headers={"X-Forwarded-For": "203.0.113.2"}).status_code
        == 429
    )


def test_application_limiters_satisfy_the_rate_limiter_protocol(
    make_settings: Callable[..., Settings],
) -> None:
    app = create_app(make_settings(), database=_HealthyDatabase())  # type: ignore[arg-type]
    for name in (
        "public_mutation_rate_limiter",
        "auth_login_rate_limiter",
        "assistant_rate_limiter",
    ):
        limiter = getattr(app.state, name)
        assert isinstance(limiter, RateLimiter)
        assert isinstance(limiter, SlidingWindowRateLimiter)
    assert app.state.assistant_rate_limiter.max_requests == 20
    assert app.state.assistant_rate_limiter.window_seconds == 300
