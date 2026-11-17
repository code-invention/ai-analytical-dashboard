import asyncio
import json
import logging
from typing import Any

import httpx
import pytest
import structlog
from fastapi import FastAPI

from aiad.config import Settings
from aiad.health import create_probe_engine
from aiad.logging import (
    ALLOWED_FIELDS,
    RequestIdMiddleware,
    bind_request_id,
    configure_logging,
    get_request_id,
)
from aiad.main import create_app

FAKE_EMAIL = "jane.doe@example.test"
FAKE_NAME = "Jane Doe"
FAKE_PASSWORD = "synthetic-password-1"  # noqa: S105
FAKE_KEY = "synthetic-api-key-1"  # gitleaks:allow
USER_UUID = "123E4567-e89b-12d3-a456-426614174000"
FAKE_TEXT = "How many hours did Jane Doe book last month?"


def _lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    out = capsys.readouterr().out
    return [json.loads(line) for line in out.splitlines() if line.strip()]


@pytest.mark.req("REQ-070")
def test_secret_and_pii_fields_never_reach_the_output(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging()
    structlog.get_logger().info(
        "login",
        password=FAKE_PASSWORD,
        api_key=FAKE_KEY,
        token="synthetic-token",  # noqa: S106
        email=FAKE_EMAIL,
        name=FAKE_NAME,
        text=FAKE_TEXT,
        record={"client": FAKE_NAME},
        user_id=USER_UUID,
    )

    raw = capsys.readouterr().out
    for value in (FAKE_PASSWORD, FAKE_KEY, "synthetic-token", FAKE_EMAIL, FAKE_NAME, FAKE_TEXT):
        assert value not in raw
    entry = json.loads(raw)
    assert entry["event"] == "login"
    assert entry["user_id"] == USER_UUID
    assert set(entry) <= ALLOWED_FIELDS


@pytest.mark.req("REQ-077")
def test_output_is_json_with_level_timestamp_and_allowed_fields_only(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    structlog.get_logger().warning(
        "sync_step", tenant_id="t-1", status=200, duration_ms=1.5, error_type="KeyError", note="x"
    )

    (entry,) = _lines(capsys)
    assert entry["level"] == "warning"
    assert "timestamp" in entry
    assert "note" not in entry
    assert entry["tenant_id"] == "t-1"
    assert entry["error_type"] == "KeyError"


@pytest.mark.req("REQ-070")
def test_exception_traceback_is_not_logged(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging()
    try:
        raise ValueError(FAKE_PASSWORD)
    except ValueError:
        structlog.get_logger().error("failed", exc_info=True, error_type="ValueError")

    raw = capsys.readouterr().out
    assert FAKE_PASSWORD not in raw
    assert "Traceback" not in raw


@pytest.mark.req("REQ-070")
def test_log_level_filters_lower_levels(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("warning")
    log = structlog.get_logger()
    log.info("quiet")
    log.error("loud")

    assert [e["event"] for e in _lines(capsys)] == ["loud"]


@pytest.mark.req("REQ-077")
def test_bound_request_id_is_available_to_jobs_and_logs(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    assert get_request_id() is None
    bind_request_id("job-req-1")
    structlog.get_logger().info("job_started")

    assert get_request_id() == "job-req-1"
    assert _lines(capsys)[0]["request_id"] == "job-req-1"


def _app() -> FastAPI:
    url = "postgresql+psycopg://u:p@127.0.0.1:1/none"
    return create_app(Settings(aiad_env="dev"), probe_engine=create_probe_engine(url))


async def _get(app: FastAPI, headers: dict[str, str] | None = None) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get("/health", headers=headers)


@pytest.mark.req("REQ-077")
async def test_request_id_from_web_is_echoed_and_logged(capsys: pytest.CaptureFixture[str]) -> None:
    app = _app()
    async with app.router.lifespan_context(app):
        response = await _get(app, {"X-Request-ID": "web-abc-123"})

    assert response.headers["X-Request-ID"] == "web-abc-123"
    completed = [e for e in _lines(capsys) if e["event"] == "request_completed"]
    assert completed[0]["request_id"] == "web-abc-123"
    assert completed[0]["status"] == response.status_code
    assert "duration_ms" in completed[0]
    assert get_request_id() is None


@pytest.mark.req("REQ-077")
async def test_unsafe_or_missing_request_id_is_replaced(capsys: pytest.CaptureFixture[str]) -> None:
    app = _app()
    async with app.router.lifespan_context(app):
        missing = await _get(app)
        unsafe = await _get(app, {"X-Request-ID": "bad id with spaces" + "x" * 80})

    for response in (missing, unsafe):
        assert len(response.headers["X-Request-ID"]) == 32
    assert missing.headers["X-Request-ID"] != unsafe.headers["X-Request-ID"]
    assert "bad id" not in unsafe.headers["X-Request-ID"]
    assert "bad id" not in capsys.readouterr().out


@pytest.mark.req("REQ-070")
async def test_unhandled_error_is_logged_with_class_only(
    capsys: pytest.CaptureFixture[str],
) -> None:
    app = _app()

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError(FAKE_EMAIL)

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/boom")

    assert response.status_code == 500
    assert len(response.headers["X-Request-ID"]) == 32
    assert FAKE_EMAIL not in response.text
    raw = capsys.readouterr().out
    assert FAKE_EMAIL not in raw
    failed = [json.loads(x) for x in raw.splitlines() if "request_failed" in x]
    assert failed[0]["error_type"] == "RuntimeError"
    assert failed[0]["request_id"]


@pytest.mark.req("REQ-070")
def test_stdlib_logger_with_traceback_is_json_and_redacted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    try:
        raise RuntimeError(FAKE_EMAIL)
    except RuntimeError:
        logging.getLogger("uvicorn.error").error(
            "Exception in ASGI application %s", FAKE_EMAIL, exc_info=True
        )
    logging.getLogger("uvicorn.access").info("GET /x?email=%s", FAKE_EMAIL)

    raw = capsys.readouterr().out
    (entry,) = [json.loads(line) for line in raw.splitlines()]
    assert entry["event"] == "stdlib_log"
    assert entry["level"] == "error"
    assert FAKE_EMAIL not in raw
    assert "Traceback" not in raw


@pytest.mark.req("REQ-070")
def test_positional_args_and_fstring_events_are_replaced(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    log = structlog.get_logger()
    log.info("login %s", FAKE_EMAIL)
    log.info(f"login {FAKE_EMAIL}")

    raw = capsys.readouterr().out
    assert FAKE_EMAIL not in raw
    assert [json.loads(line)["event"] for line in raw.splitlines()] == ["redacted_event"] * 2


@pytest.mark.req("REQ-070")
def test_non_scalar_and_overlong_values_under_allowed_keys_are_dropped(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    structlog.get_logger().info(
        "step", user_id={"email": FAKE_EMAIL}, tenant_id="t" * 500, status=200
    )

    (entry,) = _lines(capsys)
    assert "user_id" not in entry
    assert "tenant_id" not in entry
    assert entry["status"] == 200


@pytest.mark.req("REQ-070")
def test_email_and_free_text_under_allowed_keys_are_dropped(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    structlog.get_logger().info("step", status=FAKE_EMAIL, tenant_id=FAKE_TEXT, user_id=FAKE_EMAIL)
    structlog.get_logger().info("step", error_type="Jane Doe", request_id="a b", tenant_id="t-1")

    raw = capsys.readouterr().out
    assert FAKE_EMAIL not in raw
    assert FAKE_NAME not in raw
    first, second = (json.loads(line) for line in raw.splitlines())
    assert not {"status", "tenant_id", "user_id"} & set(first)
    assert "error_type" not in second
    assert "request_id" not in second
    assert second["tenant_id"] == "t-1"


@pytest.mark.req("REQ-070")
def test_non_numeric_or_bool_status_and_duration_are_dropped(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    log = structlog.get_logger()
    log.info("step", status="200", duration_ms=True)
    log.info("step", status=404, duration_ms=2.5)

    first, second = _lines(capsys)
    assert "status" not in first
    assert "duration_ms" not in first
    assert (second["status"], second["duration_ms"]) == (404, 2.5)


@pytest.mark.req("REQ-070")
def test_legitimate_token_values_still_pass(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging()
    uid = "123e4567-e89b-12d3-a456-426614174000"
    structlog.get_logger().info(
        "step", tenant_id=uid, user_id=uid, request_id="abc.DEF_1-2", error_type="OperationalError"
    )

    (entry,) = _lines(capsys)
    assert entry["tenant_id"] == uid
    assert entry["request_id"] == "abc.DEF_1-2"
    assert entry["error_type"] == "OperationalError"
    assert entry["level"] == "info"
    assert entry["timestamp"].endswith("Z")


@pytest.mark.req("REQ-070")
def test_invalid_log_level_raises_value_error_naming_the_setting() -> None:
    with pytest.raises(ValueError, match="LOG_LEVEL"):
        configure_logging("chatty")


@pytest.mark.req("REQ-070")
def test_user_id_must_be_a_uuid_and_tenant_id_may_be_a_key(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    log = structlog.get_logger()
    log.info("step", user_id="jane.doe")
    log.info("step", user_id="Jane_Doe")
    log.info("step", user_id=USER_UUID, tenant_id="code-invention")

    first, second, third = _lines(capsys)
    assert "user_id" not in first
    assert "user_id" not in second
    assert third["user_id"] == USER_UUID
    assert third["tenant_id"] == "code-invention"


@pytest.mark.req("REQ-070")
def test_stdlib_message_never_becomes_the_event_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    logging.getLogger("thirdparty").warning("jane.doe")
    logging.getLogger("thirdparty").warning("jane")

    raw = capsys.readouterr().out
    assert "jane" not in raw
    assert [e["event"] for e in _lines_from(raw)] == ["stdlib_log"] * 2


def _lines_from(raw: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


async def _drive(app: Any) -> None:
    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(_message: Any) -> None:
        return None

    await RequestIdMiddleware(app)({"type": "http", "headers": [], "path": "/x"}, receive, send)


@pytest.mark.req("REQ-070")
async def test_error_after_response_start_is_logged_as_500(
    capsys: pytest.CaptureFixture[str],
) -> None:
    async def app(_scope: Any, _receive: Any, send: Any) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        raise RuntimeError(FAKE_EMAIL)

    configure_logging()
    with pytest.raises(RuntimeError):
        await _drive(app)

    raw = capsys.readouterr().out
    assert FAKE_EMAIL not in raw
    completed = [e for e in _lines_from(raw) if e["event"] == "request_completed"]
    assert completed[0]["status"] == 500


@pytest.mark.req("REQ-070")
async def test_client_disconnect_is_logged_as_499_and_reraised(
    capsys: pytest.CaptureFixture[str],
) -> None:
    async def app(_scope: Any, _receive: Any, _send: Any) -> None:
        raise asyncio.CancelledError

    configure_logging()
    with pytest.raises(asyncio.CancelledError):
        await _drive(app)

    completed = [e for e in _lines(capsys) if e["event"] == "request_completed"]
    assert completed[0]["status"] == 499
