"""FastAPI application factory."""

from fastapi import FastAPI

from mellow import __version__
from mellow.api import health
from mellow.config import Settings, load_settings
from mellow.errors import register_error_handlers
from mellow.middleware import RequestIdMiddleware

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Tests pass explicit settings; otherwise they are loaded from env."""
    app = FastAPI(
        title="MELLOW Home",
        version=__version__,
        # Interactive docs and the schema are not exposed until authentication exists.
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings if settings is not None else load_settings()

    register_error_handlers(app)
    app.add_middleware(RequestIdMiddleware)
    app.include_router(health.router, prefix=API_PREFIX)
    return app
