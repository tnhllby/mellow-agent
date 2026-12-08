"""Request ID middleware: correlation ID, access log and last-resort error handling."""

import logging
import time
from uuid import UUID, uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from mellow.errors import internal_error_response
from mellow.log import request_id_var

REQUEST_ID_HEADER = "X-Request-ID"

access_logger = logging.getLogger("mellow.access")
logger = logging.getLogger("mellow.request")


def _parse_request_id(value: str | None) -> str | None:
    """Accept a client-supplied ID only in canonical UUID form, to keep logs clean."""
    if value is None or len(value) != 36:
        return None
    try:
        return str(UUID(value))
    except ValueError:
        return None


def _log_access(scope: Scope, status: int, duration: float) -> None:
    if status >= 500:
        level = logging.ERROR
    elif status >= 400:
        level = logging.WARNING
    else:
        level = logging.INFO
    method: str = scope["method"]
    # scope["path"] excludes the query string, which may carry sensitive values.
    path: str = scope["path"]
    access_logger.log(
        level,
        "%s %s %d",
        method,
        path,
        status,
        extra={
            "context": {
                "method": method,
                "path": path,
                "status": status,
                "duration_ms": round(duration * 1000, 1),
            }
        },
    )


class RequestIdMiddleware:
    """Assigns a request ID, returns it in `X-Request-ID`, and logs each request once.

    Unexpected exceptions are logged here with the request ID and turned into the standard
    500 error body, so they are not re-raised to the server and logged a second time.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _parse_request_id(Headers(scope=scope).get(REQUEST_ID_HEADER))
        request_id = request_id or str(uuid4())
        # request.state reads scope["state"]; copy it so shared lifespan state is not mutated.
        scope = {**scope, "state": {**scope.get("state", {}), "request_id": request_id}}
        token = request_id_var.set(request_id)
        status = 500
        response_started = False
        start = time.perf_counter()

        async def send_with_request_id(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            logger.exception("Unhandled exception while processing request")
            if response_started:
                raise
            await internal_error_response(request_id)(scope, receive, send_with_request_id)
        finally:
            _log_access(scope, status, time.perf_counter() - start)
            request_id_var.reset(token)
