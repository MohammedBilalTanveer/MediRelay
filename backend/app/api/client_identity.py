"""Client address used for rate limiting and session metadata (D-076).

The TCP peer is the client unless the deployment declares how many reverse proxies sit in front of
the app (`TRUSTED_PROXY_HOPS`). A forwarded address is honoured only when the peer itself is a
private or loopback address (a proxy inside the hosting network), and only the entry appended by the
outermost trusted proxy is used, so a client cannot choose its own rate-limit key by sending a
forged `X-Forwarded-For` header.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable

from starlette.requests import Request
from starlette.types import Scope

UNKNOWN_CLIENT = "unknown"
_FORWARDED_FOR = b"x-forwarded-for"


def _is_internal(address: str) -> bool:
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return False
    return parsed.is_private or parsed.is_loopback


def _valid_address(value: str) -> str | None:
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def _forwarded_entries(headers: Iterable[tuple[bytes, bytes]]) -> list[str]:
    entries: list[str] = []
    for name, value in headers:
        if name.lower() == _FORWARDED_FOR:
            entries.extend(part.strip() for part in value.decode("latin-1").split(","))
    return [entry for entry in entries if entry]


def resolve_client_ip(scope: Scope, trusted_proxy_hops: int) -> str:
    """Return the client address for an ASGI HTTP scope."""
    client = scope.get("client")
    peer = client[0] if client else UNKNOWN_CLIENT
    if trusted_proxy_hops <= 0 or not _is_internal(peer):
        return peer
    entries = _forwarded_entries(scope.get("headers", []))
    if len(entries) < trusted_proxy_hops:
        return peer
    return _valid_address(entries[-trusted_proxy_hops]) or peer


def request_client_ip(request: Request) -> str:
    """Client address for a request, using the application's configured proxy hops."""
    settings = getattr(request.app.state, "settings", None)
    hops = getattr(settings, "trusted_proxy_hops", 0)
    return resolve_client_ip(request.scope, hops if isinstance(hops, int) else 0)
