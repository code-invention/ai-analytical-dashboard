"""Structured JSON logging with request IDs and an allow-list redaction (AIAD-121).

API and worker call `configure_logging` once at start-up. Only allow-listed keys reach stdout:
secrets, tokens, names, emails, question text and record content are dropped by construction.
"""

import asyncio
import logging
import re
import sys
import time
import uuid
from typing import Any

import structlog
from sqlalchemy import log as sqlalchemy_log
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from structlog.contextvars import bind_contextvars, clear_contextvars, get_contextvars
from structlog.types import EventDict, Processor, WrappedLogger

REQUEST_ID_HEADER = "X-Request-ID"

# Every other key is dropped (REQ-070, REQ-077). Add a key here only if it never holds PII.
ALLOWED_FIELDS = frozenset(
    {
        "event",
        "level",
        "timestamp",
        "request_id",
        "tenant_id",
        "user_id",
        "status",
        "duration_ms",
        "error_type",
    }
)

# Event names are fixed identifiers; anything else (f-strings, "%s" args) may hold PII.
_SAFE_EVENT = re.compile(r"[a-z][a-z0-9_.]{0,63}")
REDACTED_EVENT = "redacted_event"
STDLIB_EVENT = "stdlib_log"

# A string under an allowed key must match the shape of its own field; free text, emails, names,
# IBANs and API keys fail and are dropped, not truncated (REQ-070, REQ-077).
_UUID_PATTERN = r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
# Callers may send any header: accept a short, safe token only (blocks log injection).
_SAFE_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
_STRING_FIELDS: dict[str, re.Pattern[str]] = {
    "request_id": _SAFE_REQUEST_ID,
    # Entra object ID (GUID); a name-like value such as "jane.doe" is dropped.
    "user_id": re.compile(_UUID_PATTERN),
    # Tenant key such as "code-invention", or a UUID. No run of 4 digits: an IBAN or account
    # number in lowercase must fail too. Keep new tenant keys free of long digit runs.
    "tenant_id": re.compile(rf"(?!.*[0-9]{{4}})[a-z][a-z0-9-]{{0,62}}|{_UUID_PATTERN}"),
    # Dotted lowercase module path plus a CapWords class name, at most 64 characters; "jane.doe"
    # and "pat-eu1-..." style tokens fail.
    "error_type": re.compile(r"(?!.{65})([a-z_][a-z0-9_]*\.)*[A-Z][A-Za-z0-9_]*"),
    "level": re.compile(r"debug|info|warning|error|critical"),
    "timestamp": re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z"),
}
HTTP_STATUS_RANGE = range(100, 600)
# 24 hours: longer than any request or job.
MAX_DURATION_MS = 86_400_000

logger = structlog.get_logger()


def _is_safe_value(key: str, value: object) -> bool:
    if value is None:
        return True
    if key == "status":
        return isinstance(value, int) and not isinstance(value, bool) and value in HTTP_STATUS_RANGE
    if key == "duration_ms":
        # The bounds drop nan, inf (not valid JSON) and huge ints (10**400).
        return (
            isinstance(value, int | float)
            and not isinstance(value, bool)
            and 0 <= value <= MAX_DURATION_MS
        )
    pattern = _STRING_FIELDS.get(key)
    return isinstance(value, str) and pattern is not None and pattern.fullmatch(value) is not None


def redact_to_allow_list(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    cleaned: EventDict = {}
    for key, value in event_dict.items():
        if key not in ALLOWED_FIELDS:
            continue
        if key != "event" and not _is_safe_value(key, value):
            continue
        cleaned[key] = value
    event = cleaned.get("event")
    if not isinstance(event, str) or not _SAFE_EVENT.fullmatch(event):
        cleaned["event"] = REDACTED_EVENT
    return cleaned


_LEVEL_METHODS = (
    "debug",
    "info",
    "warning",
    "warn",
    "error",
    "err",
    "fatal",
    "critical",
    "exception",
    "msg",
)


def _drop_positional_args(method: Any, *, has_level: bool) -> Any:
    # structlog formats `event % args` before any processor runs, so a "%s" call would pass the
    # argument as the event name. A call with positional args gets the fixed redacted name.
    if has_level:

        def with_level(self: Any, level: int, event: Any = None, *args: Any, **kw: Any) -> Any:
            return method(self, level, REDACTED_EVENT if args else event, **kw)

        return with_level

    def plain(self: Any, event: Any = None, *args: Any, **kw: Any) -> Any:
        return method(self, REDACTED_EVENT if args else event, **kw)

    return plain


def _bound_logger_class(min_level: int) -> type:
    base = structlog.make_filtering_bound_logger(min_level)
    patched: dict[str, Any] = {}
    for name in (*_LEVEL_METHODS, "log"):
        for attr in (name, f"a{name}"):
            method = getattr(base, attr, None)
            if method is None:
                continue
            make = _async_wrapper if attr.startswith("a") else _drop_positional_args
            patched[attr] = make(method, has_level=name == "log")
    return type("RedactingBoundLogger", (base,), patched)


def _async_wrapper(method: Any, *, has_level: bool) -> Any:
    if has_level:

        async def with_level(
            self: Any, level: int, event: Any = None, *args: Any, **kw: Any
        ) -> Any:
            return await method(self, level, REDACTED_EVENT if args else event, **kw)

        return with_level

    async def plain(self: Any, event: Any = None, *args: Any, **kw: Any) -> Any:
        return await method(self, REDACTED_EVENT if args else event, **kw)

    return plain


_stdlib_handler: logging.Handler | None = None


def configure_logging(level: str = "INFO") -> None:
    """Send JSON lines to stdout, for structlog and stdlib loggers alike (uvicorn, SQLAlchemy).

    The future worker entrypoint must call this too, and bind the request ID stored on each job.
    """
    global _stdlib_handler
    min_level = logging.getLevelNamesMapping().get(level.upper())
    if min_level is None:
        raise ValueError(f"LOG_LEVEL is not a valid level name: {level!r}")

    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        redact_to_allow_list,
    ]
    structlog.configure(
        processors=[*shared, structlog.processors.JSONRenderer()],
        wrapper_class=_bound_logger_class(min_level),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=False,
    )

    # Stdlib records use the same redaction; exc_info is not allow-listed, so it is dropped.
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=[_fixed_stdlib_event, *shared],
            # The allow-list already drops structlog's `_record` meta keys.
            processors=[structlog.processors.JSONRenderer()],
        )
    )
    root = logging.getLogger()
    if _stdlib_handler is not None:
        root.removeHandler(_stdlib_handler)
    root.addHandler(handler)
    root.setLevel(min_level)
    _stdlib_handler = handler
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.propagate = True
    # SQLAlchemy adds its own plain stdout handler when echo or echo_pool is on, for any logger
    # name (named engines, any pool class). No-op that function so every record reaches the root
    # handler. The test suite fails if a SQLAlchemy upgrade renames it.
    if not hasattr(sqlalchemy_log, "_add_default_handler"):
        raise RuntimeError("SQLAlchemy no longer has log._add_default_handler; update aiad.logging")
    sqlalchemy_log._add_default_handler = _no_default_handler  # type: ignore[assignment]
    # The middleware logs request_completed; the access log would add raw paths and queries.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def _no_default_handler(_logger: logging.Logger) -> None:
    return None


def _fixed_stdlib_event(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    # A stdlib message is free text, even if it is one lowercase word; never use it as a name.
    event_dict["event"] = STDLIB_EVENT
    return event_dict


def get_request_id() -> str | None:
    """Current request ID, for jobs and audit entries written during a request."""
    value = get_contextvars().get("request_id")
    return value if isinstance(value, str) else None


def bind_request_id(request_id: str) -> None:
    """Worker hook: bind the request ID stored on a job before it runs."""
    bind_contextvars(request_id=request_id)


class RequestIdMiddleware:
    """Take X-Request-ID from `web` (or make one), bind it to logs, echo it, log the outcome."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = Headers(scope=scope).get(REQUEST_ID_HEADER, "")
        request_id = incoming if _SAFE_REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        clear_contextvars()
        bind_request_id(request_id)
        started = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_with_id(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except asyncio.CancelledError:
            # Client disconnect: nginx-style 499 shows that no response was sent, unlike a 500.
            status_code = 499
            raise
        except Exception as exc:
            # Log a failure even when the response had started and its status was already sent.
            status_code = 500
            logger.error("request_failed", error_type=type(exc).__name__)
            if not response_started:
                # ServerErrorMiddleware sits outside this one, so add the ID here; no detail.
                plain_500 = Response("Internal Server Error", status_code=500)
                await plain_500(scope, receive, send_with_id)
            raise
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            logger.info("request_completed", status=status_code, duration_ms=duration_ms)
            clear_contextvars()
