import io
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mellow.app import create_app
from mellow.config import Settings, load_settings
from mellow.log import configure_logging
from tests.support import migrate

READY = "/api/v1/health/ready"
LIVE = "/api/v1/health/live"


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "data" / "ready.db"
    path.parent.mkdir()
    monkeypatch.setenv("MELLOW_DATABASE_PATH", str(path))
    return path


@pytest.fixture
def app(db_path: Path) -> FastAPI:
    return create_app(load_settings())


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def log_stream() -> io.StringIO:
    stream = io.StringIO()
    configure_logging(Settings(), stream=stream)
    return stream


def app_logs(stream: io.StringIO) -> list[dict[str, Any]]:
    entries = [json.loads(line) for line in stream.getvalue().splitlines()]
    return [entry for entry in entries if entry["logger"].startswith("mellow")]


def assert_database_unavailable(response: Any) -> None:
    assert response.status_code == 503
    body = response.json()
    assert body == {
        "error": {
            "code": "DATABASE_UNAVAILABLE",
            "message": "The database is unavailable.",
            "request_id": response.headers["x-request-id"],
        }
    }
    UUID(body["error"]["request_id"])


def test_ready_when_database_is_migrated(db_path: Path, client: TestClient) -> None:
    migrate(db_path)

    response = client.get(READY)

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {"database": "ok"}}


def test_not_ready_when_database_is_missing(db_path: Path, client: TestClient) -> None:
    response = client.get(READY)

    assert_database_unavailable(response)
    assert not db_path.exists(), "readiness must not create the database"


def test_not_ready_when_file_is_not_a_database(db_path: Path, client: TestClient) -> None:
    db_path.write_bytes(b"this is not an sqlite database" * 100)

    assert_database_unavailable(client.get(READY))


def test_not_ready_when_parent_directory_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MELLOW_DATABASE_PATH", str(tmp_path / "absent" / "x.db"))

    with TestClient(create_app(), raise_server_exceptions=False) as client:
        assert_database_unavailable(client.get(READY))


def test_readiness_recovers_once_database_is_migrated(db_path: Path, client: TestClient) -> None:
    assert client.get(READY).status_code == 503

    migrate(db_path)

    assert client.get(READY).status_code == 200


def test_liveness_does_not_depend_on_database(db_path: Path, client: TestClient) -> None:
    assert client.get(READY).status_code == 503

    response = client.get(LIVE)

    assert response.status_code == 200
    assert response.json()["status"] == "alive"
    assert not db_path.exists()


def test_failure_response_does_not_leak_internals(db_path: Path, client: TestClient) -> None:
    db_path.write_bytes(b"garbage" * 100)

    text = client.get(READY).text

    for leaked in (
        str(db_path.parent),
        "ready.db",
        "sqlite",
        "OperationalError",
        "Traceback",
        "file is",
    ):
        assert leaked not in text


def test_failure_is_logged_once_without_path_or_traceback(
    db_path: Path, client: TestClient, log_stream: io.StringIO
) -> None:
    response = client.get(READY)

    entries = [e for e in app_logs(log_stream) if e["logger"] == "mellow.health"]
    assert len(entries) == 1
    entry = entries[0]
    assert entry["level"] == "WARNING"
    assert entry["request_id"] == response.headers["x-request-id"]
    assert entry["context"] == {"check": "database", "error_type": "OperationalError"}
    assert "exception" not in entry
    assert str(db_path.parent) not in log_stream.getvalue()


def test_access_log_reports_503_as_error(client: TestClient, log_stream: io.StringIO) -> None:
    client.get(READY)

    access = [e for e in app_logs(log_stream) if e["logger"] == "mellow.access"]
    assert [(e["level"], e["context"]["status"]) for e in access] == [("ERROR", 503)]


def test_ready_rejects_other_methods(client: TestClient) -> None:
    response = client.post(READY)

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_unexpected_error_in_check_returns_generic_500(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_ping(_engine: object) -> None:
        raise RuntimeError("not a database error")

    monkeypatch.setattr("mellow.api.health.ping", broken_ping)

    response = client.get(READY)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"


def test_engine_is_disposed_on_shutdown(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    disposed: list[bool] = []
    monkeypatch.setattr(app.state.engine, "dispose", lambda: disposed.append(True))

    with TestClient(app):
        assert disposed == []

    assert disposed == [True]


def test_app_startup_does_not_touch_database(db_path: Path) -> None:
    with TestClient(create_app()):
        pass

    assert not db_path.exists()
