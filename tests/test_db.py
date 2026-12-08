import configparser
from importlib import resources
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from mellow.config import load_settings
from mellow.db import (
    Base,
    create_db_engine,
    create_engine_from_settings,
    create_session_factory,
)
from mellow.migrate import main as migrate_main
from tests.support import ALEMBIC_INI, alembic_config, migrate


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "data" / "test.db"
    path.parent.mkdir()
    monkeypatch.setenv("MELLOW_DATABASE_PATH", str(path))
    return path


def current_head() -> str | None:
    """Head of the packaged migrations, so tests do not pin a revision number."""
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


def test_database_path_defaults_to_relative_file() -> None:
    assert load_settings().database_path == Path("mellow.db")


def test_database_path_can_be_configured(db_path: Path) -> None:
    assert load_settings().database_path == db_path


def test_database_path_must_not_be_a_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MELLOW_DATABASE_PATH", str(tmp_path))

    with pytest.raises(ValidationError, match="not a directory"):
        load_settings()


def test_app_engine_does_not_create_missing_database(db_path: Path) -> None:
    engine = create_db_engine(db_path)

    with pytest.raises(OperationalError), engine.connect():
        pass

    engine.dispose()
    assert not db_path.exists()


def test_migrations_create_database_at_head(db_path: Path) -> None:
    migrate(db_path)

    engine = create_engine_from_settings(load_settings())
    with engine.connect() as connection:
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    engine.dispose()

    head = ScriptDirectory.from_config(alembic_config()).get_current_head()
    assert version == head
    assert head is not None


def test_migrations_are_idempotent(db_path: Path) -> None:
    migrate(db_path)
    migrate(db_path)

    engine = create_db_engine(db_path)
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT version_num FROM alembic_version")).all()
    engine.dispose()

    assert [row[0] for row in rows] == [current_head()]


def test_migration_history_is_linear() -> None:
    script = ScriptDirectory.from_config(alembic_config())

    assert len(script.get_heads()) == 1
    assert len(script.get_bases()) == 1


def test_models_match_migrations(db_path: Path) -> None:
    migrate(db_path)

    engine = create_db_engine(db_path)
    with engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    engine.dispose()

    assert diff == []


def test_connections_use_expected_pragmas(db_path: Path) -> None:
    migrate(db_path)

    engine = create_db_engine(db_path)
    with engine.connect() as connection:
        journal_mode = connection.execute(text("PRAGMA journal_mode")).scalar()
        foreign_keys = connection.execute(text("PRAGMA foreign_keys")).scalar()
        busy_timeout = connection.execute(text("PRAGMA busy_timeout")).scalar()
    engine.dispose()

    assert journal_mode == "wal"
    assert foreign_keys == 1
    assert busy_timeout == 5000


def test_session_factory_executes_queries(db_path: Path) -> None:
    migrate(db_path)
    engine = create_db_engine(db_path)
    session_factory = create_session_factory(engine)

    with session_factory() as session:
        assert session.execute(text("SELECT 1")).scalar() == 1
    engine.dispose()


def test_database_path_with_special_characters(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "dir with spaces & #hash" / "db?name.db"
    path.parent.mkdir()
    monkeypatch.setenv("MELLOW_DATABASE_PATH", str(path))

    migrate(path)

    engine = create_db_engine(path)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar() == 1
    engine.dispose()
    assert sorted(p.name for p in path.parent.iterdir() if p.suffix == ".db") == ["db?name.db"]


def test_tests_never_use_a_database_outside_tmp(tmp_path: Path) -> None:
    # The autouse fixture runs each test in tmp_path, so the default relative path lands there.
    assert load_settings().database_path.resolve().parent == tmp_path.resolve()


def test_alembic_ini_does_not_add_working_directory_to_sys_path() -> None:
    # prepend_sys_path = . would let a module in the working directory shadow real imports.
    parser = configparser.ConfigParser()
    parser.read(ALEMBIC_INI)

    assert not parser.has_option("alembic", "prepend_sys_path")


def test_dev_alembic_ini_uses_packaged_migrations() -> None:
    script = ScriptDirectory.from_config(Config(str(ALEMBIC_INI)))

    assert script.get_current_head() == current_head()


def test_migration_files_are_package_resources() -> None:
    migrations = resources.files("mellow").joinpath("migrations")

    for name in ("env.py", "script.py.mako", "versions/0001_initial.py"):
        assert migrations.joinpath(name).is_file(), name


def test_migrate_entry_point_works_from_any_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "data" / "prod.db"
    db_path.parent.mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setenv("MELLOW_ENVIRONMENT", "production")
    monkeypatch.setenv("MELLOW_DATABASE_PATH", str(db_path))

    migrate_main()

    engine = create_db_engine(db_path)
    with engine.connect() as connection:
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    engine.dispose()
    assert version == current_head()
    assert list(elsewhere.iterdir()) == []
