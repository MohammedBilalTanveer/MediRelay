"""Domain exceptions and the contract error shape (API_CONTRACT §1.1).

Every error response is `{"error": {"code", "message", "details"}}`. Internal details
(tracebacks, SQL, submitted values) are never returned to the client.
"""

from __future__ import annotations

import logging
from typing import Any, ClassVar

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("medirelay.errors")


def error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}


class AppError(Exception):
    """Base class for expected, client-visible errors."""

    status_code: ClassVar[int] = 500
    default_code: ClassVar[str] = "INTERNAL_ERROR"

    def __init__(
        self, message: str, *, code: str | None = None, details: dict[str, Any] | None = None
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.details = details or {}


class ForbiddenError(AppError):
    status_code = 403
    default_code = "FORBIDDEN"


class AuthenticationRequiredError(AppError):
    status_code = 401
    default_code = "AUTHENTICATION_REQUIRED"


class PermissionDeniedError(ForbiddenError):
    default_code = "PERMISSION_DENIED"


class FacilityScopeError(PermissionDeniedError):
    default_code = "FACILITY_SCOPE_VIOLATION"


class OrganizationScopeError(PermissionDeniedError):
    default_code = "ORGANIZATION_SCOPE_VIOLATION"


class NotFoundError(AppError):
    status_code = 404
    default_code = "NOT_FOUND"


class ConflictError(AppError):
    """State-machine, revalidation and concurrency conflicts (409)."""

    status_code = 409
    default_code = "INVALID_STATE_TRANSITION"


class BusinessValidationError(AppError):
    status_code = 422
    default_code = "PROPOSAL_VALIDATION_FAILED"


class RateLimitedError(AppError):
    status_code = 429
    default_code = "RATE_LIMITED"


_HTTP_STATUS_CODES: dict[int, str] = {
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    413: "PAYLOAD_TOO_LARGE",
}


async def _app_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)  # noqa: S101 - registered only for AppError
    headers = None
    if exc.status_code == 429:
        retry_after = exc.details.get("window_seconds", 60)
        if isinstance(retry_after, int | float) and retry_after > 0:
            headers = {"Retry-After": str(max(1, int(retry_after)))}
    return JSONResponse(
        error_body(exc.code, exc.message, exc.details),
        status_code=exc.status_code,
        headers=headers,
    )


async def _validation_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    # Submitted values are deliberately omitted so secrets (e.g. passwords) are never echoed.
    errors = [
        {
            "loc": [str(part) for part in err.get("loc", ())],
            "msg": err.get("msg", ""),
            "type": err.get("type", ""),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        error_body("VALIDATION_ERROR", "Request validation failed.", {"errors": errors}),
        status_code=422,
    )


async def _http_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    code = _HTTP_STATUS_CODES.get(exc.status_code, "HTTP_ERROR")
    message = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return JSONResponse(error_body(code, message), status_code=exc.status_code, headers=exc.headers)


async def _unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(
        error_body("INTERNAL_ERROR", "An unexpected error occurred."), status_code=500
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_exception_handler(Exception, _unexpected_error_handler)
