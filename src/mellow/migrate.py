"""Apply database migrations: `python -m mellow.migrate`.

Uses the migrations shipped inside the package, so it works from any working directory
without `alembic.ini` or a source checkout.
"""

from alembic import command
from alembic.config import Config

SCRIPT_LOCATION = "mellow:migrations"


def alembic_config(*, configure_logging: bool = True) -> Config:
    config = Config()
    config.set_main_option("script_location", SCRIPT_LOCATION)
    config.attributes["configure_logging"] = configure_logging
    return config


def main() -> None:
    command.upgrade(alembic_config(), "head")


if __name__ == "__main__":
    main()
