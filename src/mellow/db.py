"""SQLite engine, session factory and declarative base (ADR-004)."""

import sqlite3
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, MetaData, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from mellow.config import Settings

# Deterministic constraint names so Alembic can alter them later (SQLite batch migrations).
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

BUSY_TIMEOUT_MS = 5000


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _set_sqlite_pragmas(dbapi_connection: sqlite3.Connection, _record: Any) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        # WAL keeps reads responsive during writes (ARCHITECTURE §8).
        cursor.execute("PRAGMA journal_mode = WAL")
    finally:
        cursor.close()


def create_db_engine(path: Path, *, create: bool = False) -> Engine:
    """Engine for the SQLite file at `path`.

    The application uses `create=False`: the file must already exist, so a wrong path fails
    instead of silently creating an empty database. Only migrations pass `create=True`.
    """
    mode = "rwc" if create else "rw"
    uri = f"{path.resolve().as_uri()}?mode={mode}"

    def connect() -> sqlite3.Connection:
        # FastAPI runs sync code in a thread pool; the SQLAlchemy pool hands connections
        # between threads, never to two threads at once.
        return sqlite3.connect(uri, uri=True, check_same_thread=False)

    engine = create_engine("sqlite+pysqlite://", creator=connect)
    event.listen(engine, "connect", _set_sqlite_pragmas)
    return engine


def create_engine_from_settings(settings: Settings, *, create: bool = False) -> Engine:
    return create_db_engine(settings.database_path, create=create)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def ping(engine: Engine) -> None:
    """Run a trivial query. Raises SQLAlchemyError if the database is unusable."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
