import io
import json
import logging
from collections.abc import Callable, Iterator
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from mellow.app import create_app
from mellow.config import Settings
from mellow.log import REDACTED, configure_logging, request_id_var

FAKE_KEY = "test-placeholder-not-a-real-key"
LIVE = "/api/v1/health/live"

LogReader = Callable[[], list[dict[str, Any]]]


@pytest.fixture
def app() -> FastAPI:
    app = create_app(Settings())

    @app.get("/test/boom")
    async def boom() -> None:  # pyright: ignore[reportUnusedFunction]
        raise RuntimeError(f"failed while using {FAKE_KEY}")

    @app.get("/test/number")
    async def number(value: int) -> int:  # pyright: ignore[reportUnusedFunction]
        return value

    return app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def logs() -> LogReader:
    """Route logs through the real redacting JSON handler and return a parser for them."""
    stream = io.StringIO()
    configure_logging(Settings(gemini_api_key=SecretStr(FAKE_KEY)), stream=stream)
    return lambda: [json.loads(line) for line in stream.getvalue().splitlines()]


def access_entries(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [entry for entry in entries if entry["logger"] == "mellow.access"]


def app_log_text(entries: list[dict[str, Any]]) -> str:
    """Application logs only; the test client's own HTTP library logs full URLs client-side."""
    return json.dumps([entry for entry in entries if entry["logger"].startswith("mellow")])


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("GET", "/api/v1/missing", 404),
        ("POST", LIVE, 405),
        ("GET", "/test/number?value=x", 422),
        ("GET", "/test/boom", 500),
    ],
)
def test_error_body_request_id_matches_header(
    client: TestClient, method: str, path: str, status: int
) -> None:
    response = client.request(method, path)

    assert response.status_code == status
    header_id = response.headers["x-request-id"]
    UUID(header_id)
    assert response.json()["error"]["request_id"] == header_id


def test_success_response_has_request_id_header(client: TestClient) -> None:
    response = client.get(LIVE)

    assert response.status_code == 200
    UUID(response.headers["x-request-id"])


def test_each_request_gets_a_new_id(client: TestClient) -> None:
    ids = {client.get(LIVE).headers["x-request-id"] for _ in range(5)}

    assert len(ids) == 5


def test_valid_client_request_id_is_reused_in_canonical_form(client: TestClient) -> None:
    incoming = "A1B2C3D4-E5F6-4A7B-8C9D-0E1F2A3B4C5D"

    response = client.get(LIVE, headers={"X-Request-ID": incoming})

    assert response.headers["x-request-id"] == incoming.lower()


@pytest.mark.parametrize(
    "incoming",
    [
        "abc",
        "x" * 36,
        "{a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d}",
        "a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d-and-more",
        "a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d\tinjected",
    ],
)
def test_invalid_client_request_id_is_replaced(client: TestClient, incoming: str) -> None:
    response = client.get(LIVE, headers={"X-Request-ID": incoming})

    outgoing = response.headers["x-request-id"]
    assert outgoing != incoming
    UUID(outgoing)


def test_request_id_context_is_cleared_after_request(client: TestClient) -> None:
    client.get(LIVE)

    assert request_id_var.get() is None


def test_access_log_has_request_fields_without_query_string(
    client: TestClient, logs: LogReader
) -> None:
    response = client.get(f"{LIVE}?token=query-secret&note=hello")

    entries = access_entries(logs())
    assert len(entries) == 1
    entry = entries[0]
    assert entry["level"] == "INFO"
    assert entry["request_id"] == response.headers["x-request-id"]
    assert entry["context"]["method"] == "GET"
    assert entry["context"]["path"] == LIVE
    assert entry["context"]["status"] == 200
    assert isinstance(entry["context"]["duration_ms"], float)
    raw = app_log_text(logs())
    assert "query-secret" not in raw
    assert "hello" not in raw


def test_request_headers_are_not_logged(client: TestClient, logs: LogReader) -> None:
    client.get(LIVE, headers={"Authorization": "Bearer header-secret", "Cookie": "s=cookie-val"})

    raw = app_log_text(logs())
    assert "header-secret" not in raw
    assert "cookie-val" not in raw


@pytest.mark.parametrize(
    ("path", "level"),
    [(LIVE, "INFO"), ("/api/v1/missing", "WARNING"), ("/test/boom", "ERROR")],
)
def test_access_log_level_follows_status(
    client: TestClient, logs: LogReader, path: str, level: str
) -> None:
    client.get(path)

    assert [entry["level"] for entry in access_entries(logs())] == [level]


def test_unhandled_exception_is_logged_once_with_request_id_and_redacted(
    client: TestClient, logs: LogReader
) -> None:
    response = client.get("/test/boom")

    request_id = response.headers["x-request-id"]
    entries = logs()
    errors = [entry for entry in entries if "exception" in entry]
    assert len(errors) == 1
    error = errors[0]
    assert error["level"] == "ERROR"
    assert error["logger"] == "mellow.request"
    assert error["request_id"] == request_id
    assert "RuntimeError" in error["exception"]
    assert REDACTED in error["exception"]
    assert FAKE_KEY not in json.dumps(entries)
    assert FAKE_KEY not in response.text
    assert "RuntimeError" not in response.text


def test_logging_without_configuration_still_works_with_caplog(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="mellow.access"):
        client.get(LIVE)

    assert any(record.name == "mellow.access" for record in caplog.records)
