"""Structured JSON logging with request IDs and an allow-list redaction (AIAD-121).

API and worker call `configure_logging` once at start-up. Only allow-listed keys reach stdout:
secrets, tokens, names, emails, question text and record content are dropped by construction.
"""

import logging
import re
import sys
import time
import uuid

import structlog
from starlette.datastructures import MutableHeaders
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

# Callers may send any header: accept a short, safe token only (blocks log injection).
_SAFE_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")

logger = structlog.get_logger()


def redact_to_allow_list(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    return {key: value for key, value in event_dict.items() if key in ALLOWED_FIELDS}


def configure_logging(level: str = "INFO") -> None:
    """Send JSON lines to stdout. The worker entrypoint calls this too."""
    processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        redact_to_allow_list,
        structlog.processors.JSONRenderer(),
    ]
    min_level = logging.getLevelNamesMapping()[level.upper()]
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(min_level),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=False,
    )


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

        incoming = MutableHeaders(scope=scope).get(REQUEST_ID_HEADER, "")
        request_id = incoming if _SAFE_REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        clear_contextvars()
        bind_request_id(request_id)
        started = time.perf_counter()
        status_code = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception as exc:
            logger.error("request_failed", error_type=type(exc).__name__)
            raise
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            logger.info("request_completed", status=status_code, duration_ms=duration_ms)
            clear_contextvars()
