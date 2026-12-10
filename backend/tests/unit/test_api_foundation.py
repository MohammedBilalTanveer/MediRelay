"""M1 API foundation: health, meta, error shape, CORS, body limit, security headers."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.api.deps import DemoActions, SignedInAccess, require_api_access, require_permission
from app.api.rate_limit import (
    PUBLIC_MUTATION_LIMIT,
    TEST_PUBLIC_MUTATION_LIMIT,
    SlidingWindowRateLimiter,
)
from app.core.config import Settings
from app.core.errors import ConflictError, RateLimitedError, register_error_handlers
from app.main import create_app


class FakeDatabase:
    def __init__(self, healthy: bool) -> None:
        self.healthy = healthy

    def ping(self) -> bool:
        return self.healthy

    def dispose(self) -> None:
        pass


# Obvious placeholders, built at runtime so secret scanners do not mistake them for
# credentials. Neither value is, or ever was, a real secret.
FAKE_PROVIDER_KEY = "-".join(("placeholder", "provider", "value"))
ECHO_PROBE = "-".join(("submitted", "value", "must", "not", "echo"))


class _EchoBody(BaseModel):
    note: str
    quantity: int


def _app(settings: Settings, *, healthy: bool = True) -> FastAPI:
    app = create_app(settings, database=FakeDatabase(healthy))  # type: ignore[arg-type]

    @app.post("/__test/echo")
    def echo(body: _EchoBody) -> dict[str, int]:
        return {"quantity": body.quantity}

    @app.post("/__test/conflict")
    def conflict() -> None:
        raise ConflictError("Transfer is not in a state that allows this action.")

    @app.get("/__test/rate-limited")
    def rate_limited() -> None:
        raise RateLimitedError("Try again later.", details={"window_seconds": 37})

    @app.get("/__test/boom")
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    return app


@pytest.fixture
def client(make_settings: Callable[..., Settings]) -> TestClient:
    return TestClient(_app(make_settings()), raise_server_exceptions=False)


def test_health_ok_when_database_reachable(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_degraded_returns_503(make_settings: Callable[..., Settings]) -> None:
    client = TestClient(_app(make_settings(), healthy=False))
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}


def test_meta_reports_fixed_business_date_and_no_unbuilt_features(client: TestClient) -> None:
    body = client.get("/api/v1/meta").json()
    assert body["app_name"] == "MediRelay Sentinel"
    assert body["business_date"] == "2026-12-07"
    assert body["business_date_fixed"] is True
    assert body["demo_mode"] is True
    assert body["app_mode"] == "demo"
    assert body["app_data_mode"] == "synthetic"
    assert body["demo_actions_enabled"] is True
    assert body["ai_provider_status"] == "not_configured"
    # Only implemented capabilities are advertised (plan §9.2).
    assert body["supported_scenario_types"] == [
        "demand_surge",
        "supplier_delay",
        "facility_outage",
        "batch_recall",
        "route_disruption",
    ]
    assert body["algorithm_versions"] == {
        "projection": "projection-1.0.0",
        "stockout_forecast": "forecast-baseline-1.0.0",
        "expiry": "fefo-projection-1.0.0",
        "redistribution": "redistribution-1.0.0",
        "procurement": "procurement-1.0.0",
        "anomaly": "anomaly-mad-1.0.0",
        "backtest": "backtest-rolling-1.0.0",
        "equity": "equity-diagnostic-1.0.0",
        "strategy": "strategy-baseline-1.0.0",
        "scenario": "scenario-1.0.0",
        "assistant": "assistant-1.0.0",
        "consumption_trend": "consumption-trend-1.0.0",
    }
    assert "synthetic" in body["data_notice"]


def test_meta_reports_ai_available_only_with_provider_and_key(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(llm_provider="anthropic", llm_api_key=FAKE_PROVIDER_KEY)
    body = TestClient(_app(settings)).get("/api/v1/meta").json()
    assert body["ai_provider_status"] == "available"
    assert FAKE_PROVIDER_KEY not in str(body)


def test_unknown_route_uses_contract_error_shape(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    assert set(response.json()["error"]) == {"code", "message", "details"}


def test_validation_error_never_echoes_submitted_values(client: TestClient) -> None:
    response = client.post("/__test/echo", json={"note": ECHO_PROBE, "quantity": "many"})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["details"]["errors"][0]["loc"] == ["body", "quantity"]
    assert ECHO_PROBE not in response.text
    assert "many" not in response.text


def test_app_error_maps_to_status_and_code(client: TestClient) -> None:
    response = client.post("/__test/conflict")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


def test_rate_limited_app_error_includes_retry_after(client: TestClient) -> None:
    response = client.get("/__test/rate-limited")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "37"


def test_unexpected_error_is_generic_500(client: TestClient) -> None:
    response = client.get("/__test/boom")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "secret internal detail" not in response.text


def test_body_over_limit_rejected_with_413(make_settings: Callable[..., Settings]) -> None:
    client = TestClient(_app(make_settings(max_request_body_bytes=1024)))
    big = '{"note": "x", "quantity": 1, "pad": "' + "a" * 2048 + '"}'
    response = client.post(
        "/__test/echo", content=big, headers={"content-type": "application/json"}
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_streamed_body_over_limit_rejected_without_content_length(
    make_settings: Callable[..., Settings],
) -> None:
    client = TestClient(_app(make_settings(max_request_body_bytes=1024)))

    def chunks():  # type: ignore[no-untyped-def]
        yield b'{"note": "x", "quantity": 1, "pad": "'
        for _ in range(4):
            yield b"a" * 512
        yield b'"}'

    response = client.post(
        "/__test/echo", content=chunks(), headers={"content-type": "application/json"}
    )
    assert response.status_code == 413


def test_cors_allows_only_configured_origin(client: TestClient) -> None:
    allowed = client.get("/api/v1/meta", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    denied = client.get("/api/v1/meta", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in denied.headers


def test_cors_does_not_allow_unused_authorization_header(client: TestClient) -> None:
    response = client.options(
        "/api/v1/meta",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 400
    assert "authorization" not in response.headers.get("access-control-allow-headers", "").lower()


@pytest.mark.parametrize(
    ("data_mode", "app_mode"),
    [("synthetic", "demo"), ("live", "live")],
)
def test_operational_api_requires_session_in_every_data_mode(
    make_settings: Callable[..., Settings],
    data_mode: str,
    app_mode: str,
) -> None:
    client = TestClient(
        _app(make_settings(app_data_mode=data_mode, app_mode=app_mode)),
    )
    assert client.get("/api/v1/meta").status_code == 200
    response = client.get("/api/v1/facilities")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_permission_dependency_allows_granted_and_blocks_missing_permission() -> None:
    router = APIRouter(dependencies=[require_permission("inventory.read")])

    @router.get("/__test/permission")
    def permission_route() -> dict[str, bool]:
        return {"ok": True}

    app = FastAPI()
    register_error_handlers(app)
    app.include_router(router)
    app.dependency_overrides[require_api_access] = lambda: SimpleNamespace(
        user=SimpleNamespace(id="test-user"),
        permissions=frozenset({"inventory.read"}),
        roles=frozenset({"viewer"}),
    )
    assert TestClient(app).get("/__test/permission").status_code == 200

    app.dependency_overrides[require_api_access] = lambda: SimpleNamespace(
        user=SimpleNamespace(id="test-user"),
        permissions=frozenset({"facility.read"}),
        roles=frozenset({"viewer"}),
    )
    denied = TestClient(app).get("/__test/permission")
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "PERMISSION_DENIED"


def test_signed_in_access_rejects_a_missing_context_and_passes_a_present_one() -> None:
    router = APIRouter()

    @router.get("/__test/signed-in")
    def signed_in_route(access: SignedInAccess) -> dict[str, str]:
        return {"user": str(access.user.id)}

    app = FastAPI()
    register_error_handlers(app)
    app.include_router(router)
    app.dependency_overrides[require_api_access] = lambda: None
    denied = TestClient(app).get("/__test/signed-in")
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "PERMISSION_DENIED"

    app.dependency_overrides[require_api_access] = lambda: SimpleNamespace(
        user=SimpleNamespace(id="test-user")
    )
    assert TestClient(app).get("/__test/signed-in").json() == {"user": "test-user"}


def test_security_headers_present(client: TestClient) -> None:
    headers = client.get("/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"
    assert "cache-control" not in headers
    assert "content-security-policy" not in headers


def test_api_responses_are_not_cached_and_load_nothing(client: TestClient) -> None:
    for response in (
        client.get("/api/v1/meta"),
        client.get("/api/v1/auth/me"),
        client.get("/api/v1/does-not-exist"),
    ):
        assert response.headers["cache-control"] == "no-store"
        assert (
            response.headers["content-security-policy"]
            == "default-src 'none'; frame-ancestors 'none'"
        )


def test_development_api_docs_keep_their_own_page_policy(client: TestClient) -> None:
    docs = client.get("/api/docs")
    assert docs.status_code == 200
    assert "content-security-policy" not in docs.headers


def test_hsts_is_enabled_only_for_production(
    make_settings: Callable[..., Settings],
) -> None:
    development = TestClient(_app(make_settings()))
    production = TestClient(_app(make_settings(app_env="production")))

    assert "strict-transport-security" not in development.get("/health").headers
    assert production.get("/health").headers["strict-transport-security"] == "max-age=31536000"


def test_docs_disabled_in_production(make_settings: Callable[..., Settings]) -> None:
    client = TestClient(_app(make_settings(app_env="production")))
    assert client.get("/api/docs").status_code == 404
    assert client.get("/api/openapi.json").status_code == 404


def test_demo_guard_blocks_mutations_outside_demo_mode(
    make_settings: Callable[..., Settings],
) -> None:
    """State-changing routes require APP_MODE=demo."""
    for mode, expected in (("demo", 200), ("readonly", 403)):
        app = _app(make_settings(app_mode=mode))

        @app.post("/__test/mutate", dependencies=[DemoActions])
        def mutate() -> dict[str, bool]:
            return {"ok": True}

        response = TestClient(app).post("/__test/mutate")
        assert response.status_code == expected
        if expected == 403:
            assert response.json()["error"]["code"] == "DEMO_ACTIONS_DISABLED"


def test_demo_guard_blocks_live_data(
    make_settings: Callable[..., Settings],
) -> None:
    app = _app(
        make_settings(
            app_env="production",
            app_data_mode="live",
            app_mode="live",
            cors_origins=["https://frontend.example.test"],
            csrf_trusted_origins=["https://frontend.example.test"],
        )
    )

    @app.post("/__test/mutate", dependencies=[DemoActions])
    def mutate() -> dict[str, bool]:
        return {"ok": True}

    response = TestClient(app).post("/__test/mutate")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "DEMO_ACTIONS_DISABLED"


def test_public_api_mutation_budget_is_shared_across_routes(
    make_settings: Callable[..., Settings],
) -> None:
    app = _app(make_settings(app_env="development"))

    @app.get("/api/v1/__test/read")
    def read() -> dict[str, bool]:
        return {"ok": True}

    @app.post("/api/v1/__test/mutate")
    def mutate() -> dict[str, bool]:
        return {"ok": True}

    @app.post("/api/v1/__test/alternate-mutation")
    def alternate_mutation() -> dict[str, bool]:
        return {"ok": True}

    client = TestClient(app)
    for _ in range(PUBLIC_MUTATION_LIMIT + 1):
        assert client.get("/api/v1/__test/read").status_code == 200

    for _ in range(PUBLIC_MUTATION_LIMIT):
        assert client.post("/api/v1/__test/mutate").status_code == 200

    limited = client.post("/api/v1/__test/alternate-mutation")
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "300"
    assert limited.json()["error"]["code"] == "RATE_LIMITED"
    assert limited.json()["error"]["details"] == {
        "limit": PUBLIC_MUTATION_LIMIT,
        "window_seconds": 300,
    }


def test_test_environment_has_an_expanded_mutation_budget(
    make_settings: Callable[..., Settings],
) -> None:
    test_app = _app(make_settings(app_env="test"))
    development_app = _app(make_settings(app_env="development"))
    production_app = _app(make_settings(app_env="production"))
    live_test_app = _app(make_settings(app_env="test", app_data_mode="live", app_mode="readonly"))

    assert test_app.state.public_mutation_rate_limiter.max_requests == TEST_PUBLIC_MUTATION_LIMIT
    assert development_app.state.public_mutation_rate_limiter.max_requests == PUBLIC_MUTATION_LIMIT
    assert production_app.state.public_mutation_rate_limiter.max_requests == PUBLIC_MUTATION_LIMIT
    assert live_test_app.state.public_mutation_rate_limiter.max_requests == PUBLIC_MUTATION_LIMIT


def test_rate_limiter_reaps_expired_client_keys() -> None:
    now = [0.0]
    limiter = SlidingWindowRateLimiter(
        max_requests=1,
        window_seconds=10,
        time_fn=lambda: now[0],
    )

    assert limiter.allow("one-off-client")
    now[0] = 11.0
    assert limiter.allow("new-client")
    assert "one-off-client" not in limiter._hits


def test_rate_limiter_caps_active_client_keys() -> None:
    now = [0.0]
    limiter = SlidingWindowRateLimiter(
        max_requests=1,
        window_seconds=10,
        time_fn=lambda: now[0],
        max_keys=2,
    )

    assert limiter.allow("client-a")
    assert limiter.allow("client-b")
    assert not limiter.allow("client-c")
    assert len(limiter._hits) == 2
    now[0] = 11.0
    assert limiter.allow("client-c")
    assert len(limiter._hits) == 1
