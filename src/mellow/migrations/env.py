"""Alembic environment: runs migrations against the SQLite file from MELLOW settings."""

from alembic import context

# Registers model tables on Base.metadata.
import mellow.models  # noqa: F401  # pyright: ignore[reportUnusedImport]
from mellow.config import load_settings
from mellow.db import Base, create_engine_from_settings
from mellow.log import configure_logging

config = context.config
target_metadata = Base.metadata


def run_migrations_online() -> None:
    settings = load_settings()
    # Tests pass configure_logging=False to keep pytest's logging setup.
    if config.attributes.get("configure_logging", True):
        configure_logging(settings)

    # Migrations are the only code path allowed to create the database file.
    engine = create_engine_from_settings(settings, create=True)
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                # SQLite cannot ALTER most constraints; batch mode recreates tables instead.
                render_as_batch=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("Offline (SQL script) migrations are not supported.")
run_migrations_online()
