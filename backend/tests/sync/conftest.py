import uuid
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.sync.backfill import OpenConnector
from aiad.sync.contract import Connector
from db.conftest import ROLE_PASSWORD_ENV, migrated_url, owner_url  # noqa: F401

TENANT = "code-invention"
OTHER_TENANT = "ew-tec"


def role_url(base_url: str, role: str) -> str:
    password = ROLE_PASSWORD_ENV[f"AIAD_{role.removeprefix('aiad_').upper()}_DB_PASSWORD"]
    url = make_url(base_url).set(username=role, password=password)
    return url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)


@pytest.fixture
def source(migrated_url: str) -> Iterator[str]:  # noqa: F811
    """A unique synthetic source name; its rows are removed afterwards."""
    name = f"fake-{uuid.uuid4().hex[:8]}"
    yield name
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        for table in (
            "raw.record",
            "app.sync_run",
            "app.sync_cursor",
            "app.alert_log",
            "app.connector",
        ):
            conn.execute(text(f"DELETE FROM {table} WHERE source = :s"), {"s": name})  # noqa: S608
    engine.dispose()


@pytest.fixture
async def worker_engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=1)
    yield engine
    await engine.dispose()


def opened(connector: Connector) -> OpenConnector:
    """An open_connector that yields a ready connector, for tests of the run functions."""

    @asynccontextmanager
    async def open_it(_tenant_id: str, _source: str) -> AsyncIterator[Connector]:
        yield connector

    return open_it
