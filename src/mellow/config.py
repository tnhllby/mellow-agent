"""Application settings loaded from environment variables and a local `.env` file."""

import os
from ipaddress import IPv4Address, IPv6Address
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """MELLOW settings. Every variable uses the `MELLOW_` prefix, e.g. `MELLOW_PORT`.

    Environment variables take precedence over values in `.env`.
    """

    model_config = SettingsConfigDict(
        env_prefix="MELLOW_",
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="forbid",
        frozen=True,
        # Validation errors are printed before logging (and redaction) is configured;
        # never include the offending value, which may be a mistyped secret.
        hide_input_in_errors=True,
    )

    # Loopback by default; set a Tailscale interface address explicitly to allow remote access.
    host: IPv4Address | IPv6Address = IPv4Address("127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: LogLevel = "INFO"

    # SQLite database file (ADR-004). Relative paths resolve against the working directory.
    # The file is created only by migrations (`alembic upgrade head`), never by the app.
    database_path: Path = Path("mellow.db")

    # Not used in Foundation; declared so the secret is handled safely from the start.
    gemini_api_key: SecretStr | None = None

    @field_validator("host")
    @classmethod
    def reject_wildcard_host(cls, value: IPv4Address | IPv6Address) -> IPv4Address | IPv6Address:
        if value.is_unspecified:
            raise ValueError(
                "binding to all interfaces is not allowed; use loopback or a Tailscale address"
            )
        return value

    @field_validator("database_path")
    @classmethod
    def reject_directory_database_path(cls, value: Path) -> Path:
        if value.is_dir():
            raise ValueError("database_path must be a file path, not a directory")
        return value


class _ProductionSettings(Settings):
    """Production reads the process environment only (systemd); `.env` is never loaded."""

    model_config = SettingsConfigDict(env_file=None)


def load_settings() -> Settings:
    """Load settings for the environment named by MELLOW_ENVIRONMENT.

    - `development` (default): environment variables, then `.env` in the working directory.
    - `production`: environment variables only; the database path must be absolute.
    """
    environment = os.environ.get("MELLOW_ENVIRONMENT", "development")
    if environment == "development":
        return Settings()
    if environment != "production":
        raise ValueError("MELLOW_ENVIRONMENT must be 'development' or 'production'")
    settings = _ProductionSettings()
    if not settings.database_path.is_absolute():
        raise ValueError("MELLOW_DATABASE_PATH must be an absolute path in production")
    return settings
