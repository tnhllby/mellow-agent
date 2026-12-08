"""FastAPI application factory."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from mellow import __version__
from mellow.api import health
from mellow.config import Settings, load_settings
from mellow.db import create_engine_from_settings
from mellow.errors import register_error_handlers
from mellow.middleware import RequestIdMiddleware

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Tests pass explicit settings; otherwise they are loaded from env."""
    settings = settings if settings is not None else load_settings()
    # Creating the engine does not connect; a missing database only affects readiness.
    engine = create_engine_from_settings(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
        yield
        engine.dispose()

    app = FastAPI(
        title="MELLOW Home",
        version=__version__,
        lifespan=lifespan,
        # Interactive docs and the schema are not exposed until authentication exists.
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    app.state.engine = engine

    register_error_handlers(app)
    app.add_middleware(RequestIdMiddleware)
    app.include_router(health.router, prefix=API_PREFIX)
    return app
