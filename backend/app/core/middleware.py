"""Pure ASGI middleware: request-body size limit and baseline security headers."""

from __future__ import annotations

import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_body

_PAYLOAD_TOO_LARGE = json.dumps(
    error_body("PAYLOAD_TOO_LARGE", "Request body exceeds the allowed size.")
).encode()


async def _send_413(send: Send) -> None:
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(_PAYLOAD_TOO_LARGE)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": _PAYLOAD_TOO_LARGE})


class BodySizeLimitMiddleware:
    """Rejects bodies larger than `max_bytes` by Content-Length or by streamed size (413)."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if _declared_length(scope) > self.max_bytes:
            await _send_413(send)
            return
        body = _LimitedBody(self.max_bytes, receive, send)
        try:
            await self.app(scope, body.receive, body.send)
        except Exception:
            if not body.exceeded:
                raise


def _declared_length(scope: Scope) -> int:
    """The Content-Length header's value, or 0 when it is absent or not a plain number."""
    for name, value in scope.get("headers", []):
        if name == b"content-length":
            return int(value) if value.isdigit() else 0
    return 0


class _LimitedBody:
    """Counts streamed request bytes and answers 413 itself once the limit is passed."""

    def __init__(self, max_bytes: int, receive: Receive, send: Send) -> None:
        self.max_bytes = max_bytes
        self._receive = receive
        self._send = send
        self.received = 0
        self.response_started = False
        self.exceeded = False

    async def receive(self) -> Message:
        # Streamed bodies without Content-Length: answer 413 ourselves and tell the app the
        # client disconnected. (Raising here would be converted to a 400 by FastAPI.)
        if self.exceeded:
            return {"type": "http.disconnect"}
        message = await self._receive()
        if message["type"] != "http.request":
            return message
        self.received += len(message.get("body", b""))
        if self.received <= self.max_bytes:
            return message
        self.exceeded = True
        if not self.response_started:
            self.response_started = True
            await _send_413(self._send)
        return {"type": "http.disconnect"}

    async def send(self, message: Message) -> None:
        if self.exceeded:
            return  # the 413 has already been sent; drop the app's output
        if message["type"] == "http.response.start":
            self.response_started = True
        await self._send(message)


_SECURITY_HEADERS: list[tuple[bytes, bytes]] = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
]

# JSON API responses carry account, session and operational data: never cache them, and give any
# response a browser renders directly a policy that loads nothing (D-078). The development-only
# Swagger UI at /api/docs needs its own scripts and is left out.
_API_PREFIX = "/api/"
_API_DOCS_PATH = "/api/docs"
_API_HEADERS: list[tuple[bytes, bytes]] = [
    (b"cache-control", b"no-store"),
    (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'"),
]


def _is_api_path(path: str) -> bool:
    return path.startswith(_API_PREFIX) and not path.startswith(_API_DOCS_PATH)


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, *, enable_hsts: bool = False) -> None:
        self.app = app
        self.enable_hsts = enable_hsts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        defaults = _SECURITY_HEADERS + (_API_HEADERS if _is_api_path(scope.get("path", "")) else [])

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing = {name.lower() for name, _ in headers}
                headers.extend(h for h in defaults if h[0] not in existing)
                if self.enable_hsts and b"strict-transport-security" not in existing:
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)
