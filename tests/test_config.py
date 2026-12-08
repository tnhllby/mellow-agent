import shutil
import subprocess
import sys
from ipaddress import IPv4Address, IPv6Address
from pathlib import Path

import pytest
from pydantic import ValidationError

from mellow.config import Settings, load_settings

FAKE_KEY = "test-placeholder-not-a-real-key"
ENV_EXAMPLE = Path(__file__).resolve().parents[1] / ".env.example"


def test_defaults_bind_to_loopback_without_secrets() -> None:
    settings = load_settings()

    assert settings.host == IPv4Address("127.0.0.1")
    assert settings.port == 8000
    assert settings.log_level == "INFO"
    assert settings.gemini_api_key is None


def test_environment_variables_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MELLOW_HOST", "100.64.0.1")
    monkeypatch.setenv("MELLOW_PORT", "9000")
    monkeypatch.setenv("MELLOW_LOG_LEVEL", "DEBUG")

    settings = load_settings()

    assert settings.host == IPv4Address("100.64.0.1")
    assert settings.port == 9000
    assert settings.log_level == "DEBUG"


def test_ipv6_loopback_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MELLOW_HOST", "::1")

    assert load_settings().host == IPv6Address("::1")


def test_dotenv_file_is_loaded(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("MELLOW_PORT=8100\n", encoding="utf-8")

    assert load_settings().port == 8100


def test_environment_takes_precedence_over_dotenv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".env").write_text("MELLOW_PORT=8100\n", encoding="utf-8")
    monkeypatch.setenv("MELLOW_PORT", "8200")

    assert load_settings().port == 8200


@pytest.mark.parametrize("host", ["0.0.0.0", "::"])  # noqa: S104 - verifying rejection
def test_wildcard_host_is_rejected(monkeypatch: pytest.MonkeyPatch, host: str) -> None:
    monkeypatch.setenv("MELLOW_HOST", host)

    with pytest.raises(ValidationError, match="all interfaces"):
        load_settings()


@pytest.mark.parametrize("host", ["localhost", "example.com", "256.0.0.1", "not an ip"])
def test_non_ip_host_is_rejected(monkeypatch: pytest.MonkeyPatch, host: str) -> None:
    monkeypatch.setenv("MELLOW_HOST", host)

    with pytest.raises(ValidationError):
        load_settings()


@pytest.mark.parametrize("port", ["0", "65536", "-1", "http"])
def test_invalid_port_is_rejected(monkeypatch: pytest.MonkeyPatch, port: str) -> None:
    monkeypatch.setenv("MELLOW_PORT", port)

    with pytest.raises(ValidationError):
        load_settings()


def test_invalid_log_level_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MELLOW_LOG_LEVEL", "VERBOSE")

    with pytest.raises(ValidationError):
        load_settings()


def test_unknown_dotenv_key_is_rejected(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("MELLOW_PROT=8000\n", encoding="utf-8")

    with pytest.raises(ValidationError):
        load_settings()


def test_empty_secret_is_treated_as_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MELLOW_GEMINI_API_KEY", "")

    assert load_settings().gemini_api_key is None


def test_secret_is_not_exposed_in_repr_or_dump(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MELLOW_GEMINI_API_KEY", FAKE_KEY)

    settings = load_settings()

    assert settings.gemini_api_key is not None
    assert settings.gemini_api_key.get_secret_value() == FAKE_KEY
    assert FAKE_KEY not in repr(settings)
    assert FAKE_KEY not in str(settings)
    assert FAKE_KEY not in settings.model_dump_json()


def test_settings_are_immutable() -> None:
    settings = load_settings()

    with pytest.raises(ValidationError):
        settings.port = 9999  # type: ignore[misc]


def test_env_example_is_valid_and_contains_no_secret(tmp_path: Path) -> None:
    shutil.copy(ENV_EXAMPLE, tmp_path / ".env")

    settings = Settings()

    assert settings.host == IPv4Address("127.0.0.1")
    assert settings.gemini_api_key is None


@pytest.mark.parametrize(
    ("dotenv", "env"),
    [
        # Mistyped secret name: rejected as an unknown .env key.
        (f"MELLOW_GEMINI_APIKEY={FAKE_KEY}\n", {}),
        # Secret-like value in a field with the wrong type.
        ("", {"MELLOW_PORT": FAKE_KEY}),
    ],
)
def test_invalid_settings_do_not_print_values_to_stderr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dotenv: str, env: dict[str, str]
) -> None:
    (tmp_path / ".env").write_text(dotenv, encoding="utf-8")
    for name, value in env.items():
        monkeypatch.setenv(name, value)

    # Startup fails during settings validation, before uvicorn or logging are configured.
    result = subprocess.run(
        [sys.executable, "-m", "mellow"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode != 0
    assert "ValidationError" in result.stderr
    assert FAKE_KEY not in result.stderr
    assert FAKE_KEY not in result.stdout


def test_production_ignores_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".env").write_text("MELLOW_PORT=8100\n", encoding="utf-8")
    monkeypatch.setenv("MELLOW_ENVIRONMENT", "production")
    monkeypatch.setenv("MELLOW_DATABASE_PATH", str(tmp_path / "mellow.db"))

    assert load_settings().port == 8000


def test_production_reads_environment_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MELLOW_ENVIRONMENT", "production")
    monkeypatch.setenv("MELLOW_DATABASE_PATH", str(tmp_path / "mellow.db"))
    monkeypatch.setenv("MELLOW_PORT", "8200")

    assert load_settings().port == 8200


@pytest.mark.parametrize("database_path", [None, "mellow.db", "data/mellow.db"])
def test_production_requires_absolute_database_path(
    monkeypatch: pytest.MonkeyPatch, database_path: str | None
) -> None:
    monkeypatch.setenv("MELLOW_ENVIRONMENT", "production")
    if database_path is not None:
        monkeypatch.setenv("MELLOW_DATABASE_PATH", database_path)

    with pytest.raises(ValueError, match="absolute"):
        load_settings()


@pytest.mark.parametrize("environment", ["prod", "PRODUCTION", "dev", ""])
def test_unknown_environment_is_rejected(monkeypatch: pytest.MonkeyPatch, environment: str) -> None:
    monkeypatch.setenv("MELLOW_ENVIRONMENT", environment)

    with pytest.raises(ValueError, match="MELLOW_ENVIRONMENT"):
        load_settings()


def test_environment_cannot_be_switched_from_dotenv(tmp_path: Path) -> None:
    # Production is selected by the process environment only, never by a .env file.
    (tmp_path / ".env").write_text("MELLOW_ENVIRONMENT=production\n", encoding="utf-8")

    with pytest.raises(ValidationError):
        load_settings()
