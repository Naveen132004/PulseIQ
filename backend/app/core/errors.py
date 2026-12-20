"""One error envelope for the whole API (docs/api/07-api-design.md, section 7.1)."""

from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = structlog.get_logger()

HTTP_CODES = {
    400: "bad_request",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "too_large",
    429: "rate_limited",
}


class AppError(Exception):
    """Raise from services; converted to the envelope below."""

    def __init__(self, status: int, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


def envelope(
    request: Request, status: int, code: str, message: str, details: Any = None
) -> JSONResponse:
    request_id = request.state.request_id
    error = {
        "code": code,
        "message": message,
        "details": jsonable_encoder(details),
        "request_id": request_id,
    }
    return JSONResponse({"error": error}, status, headers={"X-Request-ID": request_id})


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def app_error(request: Request, exc: AppError) -> JSONResponse:
        return envelope(request, exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(HTTPException)
    def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        code = HTTP_CODES.get(exc.status_code, "error")
        return envelope(request, exc.status_code, code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Submitted values are left out: they may be health data or passwords.
        details = [
            {
                "field": ".".join(map(str, e["loc"])),
                "message": e["msg"].removeprefix("Value error, "),
            }
            for e in exc.errors()
        ]
        return envelope(request, 422, "validation_error", "Some fields are invalid.", details)

    @app.exception_handler(Exception)
    def unexpected(request: Request, exc: Exception) -> JSONResponse:
        # Only the type is logged: database messages can contain row values.
        log.error("unhandled_error", error_type=type(exc).__name__, path=request.url.path)
        return envelope(request, 500, "internal_error", "Something went wrong on our side.")
