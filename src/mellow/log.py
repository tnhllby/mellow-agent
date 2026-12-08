"""Structured JSON logging with request IDs and secret redaction."""

import json
import logging
import re
import sys
from collections.abc import Iterable, Mapping
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any, TextIO, cast

from pydantic import SecretStr

from mellow.config import Settings

REDACTED = "[REDACTED]"

# Set by RequestIdMiddleware for the duration of a request.
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

# Context keys whose values are never logged.
_SENSITIVE_KEY = re.compile(
    r"secret|token|passw|api[_-]?key|authorization|cookie|session|credential", re.IGNORECASE
)
# "api_key=abc", "token: abc", "Authorization: Bearer abc" inside free text.
_SENSITIVE_ASSIGNMENT = re.compile(
    r"\b(api[_-]?key|token|secret|password|authorization)(\s*[:=]\s*)(?:bearer\s+)?[^\s\"'&,;]+",
    re.IGNORECASE,
)


def _redact_keys(value: object) -> object:
    if isinstance(value, Mapping):
        items = cast(Mapping[object, object], value).items()
        return {
            str(key): REDACTED if _SENSITIVE_KEY.search(str(key)) else _redact_keys(item)
            for key, item in items
        }
    if isinstance(value, list | tuple):
        return [_redact_keys(item) for item in cast(Iterable[object], value)]
    return value


class JsonFormatter(logging.Formatter):
    """One JSON object per line. Structured fields go in `extra={"context": {...}}`."""

    def __init__(self, secrets: Iterable[str] = ()) -> None:
        super().__init__()
        values = {secret for secret in secrets if secret}
        # Also match secrets as they appear inside JSON strings (escaped quotes, backslashes).
        values |= {json.dumps(secret)[1:-1] for secret in values}
        # Longest first so a secret that contains another is replaced whole.
        self._secrets = sorted(values, key=len, reverse=True)

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        context = getattr(record, "context", None)
        if context is not None:
            entry["context"] = _redact_keys(context)
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return self.redact(json.dumps(entry, default=str))

    def redact(self, text: str) -> str:
        for secret in self._secrets:
            text = text.replace(secret, REDACTED)
        return _SENSITIVE_ASSIGNMENT.sub(lambda m: f"{m[1]}{m[2]}{REDACTED}", text)


def _secret_values(settings: Settings) -> list[str]:
    values = (getattr(settings, name) for name in type(settings).model_fields)
    return [value.get_secret_value() for value in values if isinstance(value, SecretStr)]


def configure_logging(settings: Settings, stream: TextIO | None = None) -> None:
    """Route all logs (including uvicorn's) through one redacting JSON handler on stderr."""
    handler = logging.StreamHandler(stream if stream is not None else sys.stderr)
    handler.setFormatter(JsonFormatter(_secret_values(settings)))
    root = logging.getLogger()
    for existing in root.handlers[:]:
        root.removeHandler(existing)
    root.addHandler(handler)
    root.setLevel(settings.log_level)
