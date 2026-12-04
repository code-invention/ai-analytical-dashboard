import asyncio
import base64
import os
from collections.abc import AsyncIterator, Awaitable, Callable

import httpx
import pytest
import structlog
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from aiad.config import Settings
from aiad.health import create_probe_engine, database_is_up, get_db_probe, router
from aiad.main import create_app

_KEY = base64.b64encode(bytes(range(32))).decode()
ProbeFactory = Callable[[], Callable[[], Awaitable[None]]]


def _app_with_probe(probe: Callable[[], Awaitable[None]]) -> FastAPI:
    app = create_app(Settings(aiad_env="dev"))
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
        aiad_env="dev",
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
    app = create_app(
        Settings(aiad_env="dev"),
        engine=create_async_engine(url),
        probe_engine=create_probe_engine(url),
    )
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
    url = "postgresql+psycopg://u:p@127.0.0.1:1/none"
    app = create_app(
        Settings(aiad_env="dev"),
        engine=create_async_engine(url),
        probe_engine=create_probe_engine(url),
    )
    async with app.router.lifespan_context(app):
        response = await _get(app)

    assert response.status_code == 503
    assert response.json() == {"status": "ok"}


@pytest.mark.req("REQ-062")
async def test_probe_failure_logs_class_name_but_not_message() -> None:
    async def down() -> None:
        raise ConnectionError("host=secret-host role=aiad_app")

    with structlog.testing.capture_logs() as logs:
        assert await database_is_up(down) is False

    assert logs == [
        {"event": "health_db_probe_failed", "error_type": "ConnectionError", "log_level": "warning"}
    ]


@pytest.mark.req("REQ-062")
@pytest.mark.parametrize("env", ["staging", "production"])
def test_empty_db_password_is_rejected_outside_dev(env: str) -> None:
    settings = Settings.model_validate(
        {"aiad_env": env, "session_secret": "s", "credentials_encryption_key": _KEY}
    )
    with pytest.raises(ValueError, match="AIAD_APP_DB_PASSWORD"):
        settings.database_url()
    with pytest.raises(ValueError, match="AIAD_APP_DB_PASSWORD"):
        create_app(settings)


@pytest.mark.req("REQ-062")
def test_empty_db_password_is_allowed_in_dev_and_set_password_in_production() -> None:
    create_app(Settings(aiad_env="dev"))
    create_app(
        Settings(
            aiad_env="production",
            aiad_app_db_password=SecretStr("pw"),  # noqa: S106
            session_secret=SecretStr("s"),  # noqa: S106
            credentials_encryption_key=SecretStr(_KEY),
        )
    )


@pytest.mark.req("REQ-068")
@pytest.mark.parametrize("env", ["staging", "production"])
def test_empty_session_secret_is_rejected_outside_dev(env: str) -> None:
    settings = Settings(
        aiad_env=env,
        aiad_app_db_password=SecretStr("pw"),  # noqa: S106
        credentials_encryption_key=SecretStr(_KEY),
    )
    with pytest.raises(ValueError, match="SESSION_SECRET"):
        create_app(settings)


@pytest.mark.req("REQ-062")
def test_unknown_or_missing_aiad_env_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AIAD_ENV", raising=False)
    with pytest.raises(ValueError, match="aiad_env"):
        Settings.model_validate({"aiad_env": "qa"})
    with pytest.raises(ValueError, match="aiad_env"):
        Settings.model_validate({})


@pytest.mark.req("REQ-062")
async def test_probe_recovers_after_a_failed_probe() -> None:
    calls = 0

    async def flaky() -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ConnectionError("restart")

    assert await database_is_up(flaky) is False
    assert await database_is_up(flaky) is True


@pytest.mark.req("REQ-062")
def test_probe_engine_does_not_pool_connections() -> None:
    engine = create_probe_engine("postgresql+psycopg://u:p@127.0.0.1:1/none")

    assert isinstance(engine.pool, NullPool)
