"""Shared test helpers."""

from pathlib import Path

from alembic import command
from alembic.config import Config

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def alembic_config() -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["configure_logging"] = False
    return config


def migrate(db_path: Path) -> None:
    """Upgrade to head. MELLOW_DATABASE_PATH must already point at db_path."""
    command.upgrade(alembic_config(), "head")
    assert db_path.is_file()
