from collections.abc import Iterator
from ipaddress import IPv4Address
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import mellow.__main__ as entry_point
from mellow import __version__
from mellow.app import create_app
from mellow.config import Settings

INTERNAL_DETAIL = "internal-detail-that-must-not-leak"


@pytest.fixture
def app() -> FastAPI:
    app = create_app(Settings())

    # Test-only routes to exercise the error handlers.
    @app.get("/test/boom")
    async def boom() -> None:  # pyright: ignore[reportUnusedFunction]
        raise RuntimeError(INTERNAL_DETAIL)

    @app.get("/test/number")
    async def number(value: int) -> int:  # pyright: ignore[reportUnusedFunction]
        return value

    return app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def assert_error_shape(body: dict[str, Any], code: str) -> None:
    assert set(body) == {"error"}
    error = body["error"]
    assert set(error) == {"code", "message", "request_id"}
    assert error["code"] == code
    UUID(error["request_id"])


def test_live_reports_alive(client: TestClient) -> None:
    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive", "service": "mellow-api", "version": __version__}


def test_live_rejects_other_methods(client: TestClient) -> None:
    response = client.post("/api/v1/health/live")

    assert response.status_code == 405
    assert response.headers["allow"] == "GET"
    assert_error_shape(response.json(), "METHOD_NOT_ALLOWED")


def test_unknown_route_returns_error_shape(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert_error_shape(response.json(), "NOT_FOUND")


def test_unhandled_exception_hides_details(client: TestClient) -> None:
    response = client.get("/test/boom")

    assert response.status_code == 500
    assert_error_shape(response.json(), "INTERNAL_ERROR")
    assert INTERNAL_DETAIL not in response.text
    assert "Traceback" not in response.text
    assert "RuntimeError" not in response.text


def test_validation_error_does_not_echo_input(client: TestClient) -> None:
    response = client.get("/test/number", params={"value": "injected-value"})

    assert response.status_code == 422
    assert_error_shape(response.json(), "VALIDATION_ERROR")
    assert "injected-value" not in response.text


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_docs_are_not_exposed(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_create_app_uses_given_settings() -> None:
    settings = Settings(port=8123)

    app = create_app(settings)

    assert app.state.settings is settings


def test_create_app_loads_settings_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MELLOW_PORT", "8124")

    app = create_app()

    assert app.state.settings.port == 8124


def test_entry_point_runs_uvicorn_with_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(app: object, **kwargs: Any) -> None:
        calls.append({"app": app, **kwargs})

    monkeypatch.setenv("MELLOW_HOST", "100.64.0.1")
    monkeypatch.setenv("MELLOW_PORT", "8125")
    monkeypatch.setenv("MELLOW_LOG_LEVEL", "WARNING")
    monkeypatch.setattr(entry_point.uvicorn, "run", fake_run)
    configured: list[Settings] = []
    monkeypatch.setattr(entry_point, "configure_logging", configured.append)

    entry_point.main()

    assert len(calls) == 1
    assert isinstance(calls[0]["app"], FastAPI)
    assert calls[0]["host"] == str(IPv4Address("100.64.0.1"))
    assert calls[0]["port"] == 8125
    assert calls[0]["log_level"] == "warning"
    # Our redacting handler replaces uvicorn's logging config and its query-string access log.
    assert calls[0]["log_config"] is None
    assert calls[0]["access_log"] is False
    assert len(configured) == 1
