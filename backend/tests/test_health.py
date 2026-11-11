import asyncio
import os
from collections.abc import AsyncIterator, Awaitable, Callable

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.config import Settings
from aiad.health import get_db_probe, router
from aiad.main import create_app

ProbeFactory = Callable[[], Callable[[], Awaitable[None]]]


def _app_with_probe(probe: Callable[[], Awaitable[None]]) -> FastAPI:
    app = create_app(Settings())
    app.dependency_overrides[get_db_probe] = lambda: probe
    return app


async def _get(app: FastAPI) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get("/health")


@pytest.mark.req("REQ-062")
async def test_health_returns_200_and_minimal_body_when_db_is_up() -> None:
    async def ok() -> None:
        return None

    response = await _get(_app_with_probe(ok))

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.req("REQ-062")
async def test_health_returns_503_with_same_body_when_db_raises() -> None:
    async def down() -> None:
        raise ConnectionError("db down: secret-host")

    response = await _get(_app_with_probe(down))

    assert response.status_code == 503
    assert response.json() == {"status": "ok"}
    assert "secret-host" not in response.text


@pytest.mark.req("REQ-062")
async def test_health_returns_503_when_db_is_slower_than_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("aiad.health.PROBE_TIMEOUT_SECONDS", 0.05)

    async def slow() -> None:
        await asyncio.sleep(1)

    response = await _get(_app_with_probe(slow))

    assert response.status_code == 503
    assert response.json() == {"status": "ok"}


@pytest.mark.req("REQ-062")
def test_health_route_is_registered_once() -> None:
    assert [r.path for r in router.routes] == ["/health"]  # type: ignore[attr-defined]


@pytest.mark.req("REQ-062")
def test_database_url_is_built_from_settings_without_leaking_password() -> None:
    settings = Settings(
        database_host="h",
        database_port=5433,
        database_name="n",
        aiad_app_db_password=SecretStr("pw"),  # noqa: S106
    )

    url = settings.database_url()

    assert url.username == "aiad_app"
    assert url.host == "h"
    assert url.port == 5433
    assert url.database == "n"
    assert "pw" not in repr(settings)


@pytest.fixture
async def pg_app() -> AsyncIterator[FastAPI]:
    url = os.environ["AIAD_TEST_DATABASE_URL"]
    engine = create_async_engine(url)
    app = create_app(Settings(), engine=engine)
    async with app.router.lifespan_context(app):
        yield app


@pytest.mark.req("REQ-062")
@pytest.mark.skipif(
    "AIAD_TEST_DATABASE_URL" not in os.environ,
    reason="needs PostgreSQL 16 in AIAD_TEST_DATABASE_URL",
)
async def test_integration_health_is_200_against_postgres(pg_app: FastAPI) -> None:
    response = await _get(pg_app)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.req("REQ-062")
async def test_health_is_503_when_postgres_is_unreachable() -> None:
    engine = create_async_engine(
        "postgresql+psycopg://u:p@127.0.0.1:1/none", connect_args={"connect_timeout": 1}
    )
    app = create_app(Settings(), engine=engine)
    async with app.router.lifespan_context(app):
        response = await _get(app)

    assert response.status_code == 503
    assert response.json() == {"status": "ok"}
