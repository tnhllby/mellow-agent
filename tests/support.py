"""Shared test helpers."""

from pathlib import Path

from alembic import command
from alembic.config import Config

from mellow.migrate import alembic_config as package_alembic_config

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def alembic_config() -> Config:
    return package_alembic_config(configure_logging=False)


def migrate(db_path: Path) -> None:
    """Upgrade to head. MELLOW_DATABASE_PATH must already point at db_path."""
    command.upgrade(alembic_config(), "head")
    assert db_path.is_file()
