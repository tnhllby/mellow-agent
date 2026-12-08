import io
import json
import logging
import sys
from typing import Any

from pydantic import SecretStr

from mellow.config import Settings
from mellow.log import REDACTED, JsonFormatter, configure_logging, request_id_var

FAKE_KEY = "test-placeholder-not-a-real-key"


def format_record(formatter: JsonFormatter, **fields: Any) -> dict[str, Any]:
    line = formatter.format(logging.makeLogRecord({"name": "mellow.test", **fields}))
    assert "\n" not in line
    return json.loads(line)


def test_formatter_emits_one_json_object_with_standard_fields() -> None:
    entry = format_record(JsonFormatter(), msg="hello %s", args=("world",), levelname="INFO")

    assert entry["message"] == "hello world"
    assert entry["level"] == "INFO"
    assert entry["logger"] == "mellow.test"
    assert entry["request_id"] is None
    assert entry["ts"].endswith("+00:00")


def test_formatter_includes_current_request_id() -> None:
    token = request_id_var.set("00000000-0000-4000-8000-000000000000")
    try:
        entry = format_record(JsonFormatter(), msg="inside request")
    finally:
        request_id_var.reset(token)

    assert entry["request_id"] == "00000000-0000-4000-8000-000000000000"


def test_multiline_message_stays_on_one_line() -> None:
    entry = format_record(JsonFormatter(), msg="line one\nfake log line")

    assert entry["message"] == "line one\nfake log line"


def test_known_secret_is_redacted_everywhere() -> None:
    formatter = JsonFormatter([FAKE_KEY])
    try:
        raise RuntimeError(f"failure involving {FAKE_KEY}")
    except RuntimeError:
        exc_info = sys.exc_info()

    line = formatter.format(
        logging.makeLogRecord(
            {
                "msg": f"message with {FAKE_KEY}",
                "context": {"note": f"context with {FAKE_KEY}"},
                "exc_info": exc_info,
            }
        )
    )

    assert FAKE_KEY not in line
    entry = json.loads(line)
    assert entry["message"] == f"message with {REDACTED}"
    assert entry["context"]["note"] == f"context with {REDACTED}"
    assert "RuntimeError" in entry["exception"]
    assert REDACTED in entry["exception"]


def test_secret_with_json_special_characters_is_redacted() -> None:
    secret = 'quote"and\\backslash'  # noqa: S105 - fake value for redaction test
    line = JsonFormatter([secret]).format(logging.makeLogRecord({"msg": f"value {secret}"}))

    assert "quote" not in line
    assert json.loads(line)["message"] == f"value {REDACTED}"


def test_sensitive_context_keys_are_redacted_recursively() -> None:
    context = {
        "api_key": "a1",
        "nested": {"Authorization": "a2", "path": "/kept"},
        "items": [{"password": "a3"}, {"session_id": "a4"}],
        "status": 200,
    }

    entry = format_record(JsonFormatter(), msg="m", context=context)

    assert entry["context"] == {
        "api_key": REDACTED,
        "nested": {"Authorization": REDACTED, "path": "/kept"},
        "items": [{"password": REDACTED}, {"session_id": REDACTED}],
        "status": 200,
    }


def test_secret_assignments_in_free_text_are_redacted() -> None:
    message = "token=abc123 api-key: def456 Authorization: Bearer ghi789 count=3"

    entry = format_record(JsonFormatter(), msg=message)

    for value in ("abc123", "def456", "ghi789"):
        assert value not in entry["message"]
    assert "count=3" in entry["message"]


def test_configure_logging_redacts_settings_secrets_end_to_end() -> None:
    stream = io.StringIO()
    configure_logging(Settings(gemini_api_key=SecretStr(FAKE_KEY)), stream=stream)

    logging.getLogger("mellow.test").warning("leaking %s", FAKE_KEY)

    output = stream.getvalue()
    assert FAKE_KEY not in output
    assert json.loads(output)["message"] == f"leaking {REDACTED}"


def test_configure_logging_replaces_handlers_and_applies_level() -> None:
    stream = io.StringIO()
    configure_logging(Settings(log_level="WARNING"), stream=stream)

    logging.getLogger("mellow.test").info("suppressed")
    logging.getLogger("mellow.test").warning("kept")

    root = logging.getLogger()
    assert len(root.handlers) == 1
    assert root.level == logging.WARNING
    lines = stream.getvalue().splitlines()
    assert [json.loads(line)["message"] for line in lines] == ["kept"]
