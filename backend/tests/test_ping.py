from types import TracebackType
from typing import Any, cast

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.config import Settings
from aiad.health import create_probe_engine
from aiad.main import create_app


class _RecordingConnection:
    def __init__(self, statements: list[str]) -> None:
        self._statements = statements

    async def __aenter__(self) -> "_RecordingConnection":
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None

    async def execute(self, statement: Any) -> None:
        self._statements.append(str(statement))


class _RecordingEngine:
    """Stands in for the probe engine and records every statement the handler runs."""

    def __init__(self) -> None:
        self.statements: list[str] = []

    def connect(self) -> _RecordingConnection:
        return _RecordingConnection(self.statements)

    async def dispose(self) -> None:
        return None


async def _get(app: FastAPI) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get("/api/ping")


@pytest.mark.req("REQ-062")
async def test_ping_returns_exactly_db_ok_and_runs_only_select_1() -> None:
    engine = _RecordingEngine()
    app = create_app(Settings(aiad_env="dev"), probe_engine=cast(AsyncEngine, engine))

    async with app.router.lifespan_context(app):
        response = await _get(app)

    assert response.status_code == 200
    assert response.text == '{"db":"ok"}'
    assert engine.statements == ["SELECT 1"]


@pytest.mark.req("REQ-062")
async def test_ping_returns_503_without_detail_when_postgres_is_unreachable() -> None:
    url = "postgresql+psycopg://u:secret-pw@127.0.0.1:1/none"
    app = create_app(Settings(aiad_env="dev"), probe_engine=create_probe_engine(url))

    async with app.router.lifespan_context(app):
        response = await _get(app)

    assert response.status_code == 503
    assert response.json() == {"db": "down"}
    assert "secret-pw" not in response.text
