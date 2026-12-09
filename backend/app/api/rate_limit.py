"""In-process sliding-window rate limiter (single-process demo only, D-056 §6, D-076).

Routes and middleware depend on the `RateLimiter` protocol, so a shared store (for example Redis)
can replace the in-memory limiter for multi-instance deployments without touching call sites.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Protocol, runtime_checkable

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.client_identity import resolve_client_ip
from app.core.errors import error_body

PUBLIC_MUTATION_LIMIT = 20
PUBLIC_MUTATION_WINDOW_SECONDS = 300
TEST_PUBLIC_MUTATION_LIMIT = 10_000
ASSISTANT_CHAT_LIMIT = 20
ASSISTANT_CHAT_WINDOW_SECONDS = 300


@runtime_checkable
class RateLimiter(Protocol):
    """A per-key request budget: `allow` records a hit and reports whether it fits."""

    max_requests: int
    window_seconds: float

    def allow(self, key: str) -> bool: ...

    def reset(self) -> None: ...


def app_rate_limiter(request: Request, name: str) -> RateLimiter:
    """Return the limiter stored on application state, failing closed when it is missing."""
    limiter = getattr(request.app.state, name, None)
    if not isinstance(limiter, RateLimiter):
        raise RuntimeError(f"Rate limiter '{name}' is not initialized")
    return limiter


class SlidingWindowRateLimiter:
    def __init__(
        self,
        max_requests: int = 20,
        window_seconds: float = 300.0,
        time_fn: Callable[[], float] = time.monotonic,
        max_keys: int = 10_000,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._time = time_fn
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._last_sweep = self._time()
        self._sweep_interval = max(1.0, min(window_seconds, 60.0))

    def allow(self, key: str) -> bool:
        """Record a hit and return True while the key is within its limit."""
        now = self._time()
        cutoff = now - self.window_seconds
        with self._lock:
            if now - self._last_sweep >= self._sweep_interval:
                self._remove_expired(cutoff)
                self._last_sweep = now
            if key not in self._hits and len(self._hits) >= self.max_keys:
                self._remove_expired(cutoff)
                if len(self._hits) >= self.max_keys:
                    return False
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if not hits:
                self._hits.pop(key, None)
                hits = self._hits.setdefault(key, deque())
            if len(hits) >= self.max_requests:
                return False
            hits.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _remove_expired(self, cutoff: float) -> None:
        stale_keys = [
            stored_key
            for stored_key, stored_hits in self._hits.items()
            if not stored_hits or stored_hits[-1] <= cutoff
        ]
        for stale_key in stale_keys:
            del self._hits[stale_key]


class PublicMutationRateLimitMiddleware:
    """Apply one per-client budget across API mutation requests."""

    def __init__(self, app: ASGIApp, limiter: RateLimiter, trusted_proxy_hops: int = 0) -> None:
        self.app = app
        self.limiter = limiter
        self.trusted_proxy_hops = trusted_proxy_hops

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] in {"POST", "PUT", "PATCH", "DELETE"}
            and scope.get("path", "").startswith("/api/v1/")
        ):
            client_ip = resolve_client_ip(scope, self.trusted_proxy_hops)
            if not self.limiter.allow(client_ip):
                response = JSONResponse(
                    error_body(
                        "RATE_LIMITED",
                        "Too many state-changing or compute-heavy requests; try again later.",
                        {
                            "limit": self.limiter.max_requests,
                            "window_seconds": int(self.limiter.window_seconds),
                        },
                    ),
                    status_code=429,
                    headers={"Retry-After": str(int(self.limiter.window_seconds))},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
