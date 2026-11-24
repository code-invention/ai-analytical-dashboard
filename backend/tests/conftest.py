import asyncio
import logging
import sys
from collections.abc import Iterator

import pytest
import structlog

import aiad.logging as aiad_logging

_LOGGERS = ("", "uvicorn", "uvicorn.error", "uvicorn.access", "sqlalchemy.engine.Engine")


@pytest.fixture(autouse=True)
def _restore_logging() -> Iterator[None]:
    """`configure_logging` changes global state; give every test the state it started with."""
    saved = [
        (logging.getLogger(n), list(logging.getLogger(n).handlers), logging.getLogger(n).level)
        for n in _LOGGERS
    ]
    propagate = {n: logging.getLogger(n).propagate for n in _LOGGERS}
    config = structlog.get_config()
    handler = aiad_logging._stdlib_handler
    yield
    for lg, handlers, level in saved:
        lg.handlers[:] = handlers
        lg.setLevel(level)
        lg.propagate = propagate[lg.name if lg.name != "root" else ""]
    structlog.configure(**config)
    aiad_logging._stdlib_handler = handler
    structlog.contextvars.clear_contextvars()


@pytest.fixture(scope="session")
def event_loop_policy() -> asyncio.AbstractEventLoopPolicy:
    """psycopg async needs the selector loop on Windows; Linux CI keeps the default."""
    if sys.platform == "win32":
        return asyncio.WindowsSelectorEventLoopPolicy()
    return asyncio.DefaultEventLoopPolicy()
