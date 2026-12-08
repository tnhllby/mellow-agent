"""Health endpoints.

Liveness must not depend on SQLite, Gemini or the music library. Readiness checks SQLite only.
"""

import logging
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from mellow import __version__
from mellow.db import ping
from mellow.errors import error_response

router = APIRouter(prefix="/health", tags=["health"])
logger = logging.getLogger("mellow.health")


class LiveResponse(BaseModel):
    status: Literal["alive"]
    service: Literal["mellow-api"]
    version: str


class ReadyChecks(BaseModel):
    database: Literal["ok"]


class ReadyResponse(BaseModel):
    status: Literal["ready"]
    checks: ReadyChecks


@router.get("/live")
async def live() -> LiveResponse:
    return LiveResponse(status="alive", service="mellow-api", version=__version__)


# Sync handler: FastAPI runs it in a thread pool, so blocking SQLite I/O does not stall the loop.
@router.get("/ready", response_model=None)
def ready(request: Request) -> ReadyResponse | JSONResponse:
    engine: Engine = request.app.state.engine
    try:
        ping(engine)
    except SQLAlchemyError as exc:
        # Polled often: one line with the error class, no traceback, no path or driver message.
        logger.warning(
            "Readiness check failed: database unavailable",
            extra={"context": {"check": "database", "error_type": type(exc).__name__}},
        )
        return error_response(request, 503, "DATABASE_UNAVAILABLE", "The database is unavailable.")
    return ReadyResponse(status="ready", checks=ReadyChecks(database="ok"))
