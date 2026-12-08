import shutil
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
