"""Stable error response shape. Clients never see stack traces or exception details."""

from collections.abc import Mapping
from http import HTTPStatus
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

_HTTP_ERROR_CODES = {
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
}


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


def _request_id(request: Request) -> str:
    # Set by RequestIdMiddleware; the fallback only applies if the middleware is absent.
    request_id = getattr(request.state, "request_id", None)
    return request_id if isinstance(request_id, str) else str(uuid4())


def _json_error(
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(error=ErrorDetail(code=code, message=message, request_id=request_id))
    return JSONResponse(body.model_dump(), status_code=status_code, headers=headers)


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    return _json_error(status_code, code, message, _request_id(request), headers)


def internal_error_response(request_id: str) -> JSONResponse:
    """Response for unexpected exceptions; used by RequestIdMiddleware."""
    return _json_error(500, "INTERNAL_ERROR", "An internal error occurred.", request_id)


async def _http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, StarletteHTTPException):  # registered for this type only
        raise TypeError("unexpected exception type") from exc
    code = _HTTP_ERROR_CODES.get(exc.status_code, "HTTP_ERROR")
    # Use the standard phrase rather than exc.detail, which may contain internal information.
    message = HTTPStatus(exc.status_code).phrase
    return error_response(request, exc.status_code, code, message, exc.headers)


async def _validation_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Input values are not echoed back to the client.
    return error_response(request, 422, "VALIDATION_ERROR", "The request is invalid.")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(RequestValidationError, _validation_exception_handler)
