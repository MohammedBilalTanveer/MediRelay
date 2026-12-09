"""FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.algorithms.types import Policy
from app.api import health
from app.api.rate_limit import (
    ASSISTANT_CHAT_LIMIT,
    ASSISTANT_CHAT_WINDOW_SECONDS,
    PUBLIC_MUTATION_LIMIT,
    PUBLIC_MUTATION_WINDOW_SECONDS,
    TEST_PUBLIC_MUTATION_LIMIT,
    PublicMutationRateLimitMiddleware,
    SlidingWindowRateLimiter,
)
from app.api.v1 import api_router
from app.api.v1.auth import router as auth_router
from app.api.v1.meta import router as meta_router
from app.core.clock import Clock, build_clock
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.middleware import BodySizeLimitMiddleware, SecurityHeadersMiddleware
from app.core.policy import DEFAULT_POLICY
from app.db.session import Database


def create_app(
    settings: Settings | None = None,
    *,
    database: Database | None = None,
    clock: Clock | None = None,
    policy: Policy | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    database = database or Database(
        settings.database_url, connect_timeout_seconds=settings.database_connect_timeout_seconds
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        database.dispose()

    app = FastAPI(
        title="MediRelay Sentinel API",
        version=__version__,
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.database = database
    app.state.clock = clock or build_clock(settings)
    app.state.policy = policy or DEFAULT_POLICY
    app.state.public_mutation_rate_limiter = SlidingWindowRateLimiter(
        max_requests=(
            TEST_PUBLIC_MUTATION_LIMIT
            if (
                settings.app_env == "test"
                and settings.app_data_mode == "synthetic"
                and settings.app_mode == "demo"
            )
            else PUBLIC_MUTATION_LIMIT
        ),
        window_seconds=PUBLIC_MUTATION_WINDOW_SECONDS,
    )
    app.state.auth_login_rate_limiter = SlidingWindowRateLimiter(
        max_requests=settings.auth_login_limit,
        window_seconds=settings.auth_login_window_seconds,
    )
    app.state.assistant_rate_limiter = SlidingWindowRateLimiter(
        max_requests=ASSISTANT_CHAT_LIMIT,
        window_seconds=ASSISTANT_CHAT_WINDOW_SECONDS,
    )

    # Middleware order: last added runs first.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )
    app.add_middleware(
        PublicMutationRateLimitMiddleware,
        limiter=app.state.public_mutation_rate_limiter,
        trusted_proxy_hops=settings.trusted_proxy_hops,
    )
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_body_bytes)
    app.add_middleware(
        SecurityHeadersMiddleware,
        enable_hsts=settings.app_env == "production",
    )

    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(meta_router, prefix="/api/v1")
    app.include_router(api_router, prefix="/api/v1")
    return app


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )


_settings = get_settings()
_configure_logging(_settings.log_level)
app = create_app(_settings)
