"""GET /api/freshness: status per source and tenant isolation (REQ-013, REQ-075)."""

from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.api.freshness import classify
from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.tenancy.deps import get_tenant_session
from db.conftest import migrated_url, owner_url  # noqa: F401  (database fixtures)
from isolation.support import role_url

_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_NOW = datetime(2026, 2, 1, 12, 0, tzinfo=UTC)
_TENANT = "code-invention"


def _client(
    roles: tuple[str, ...], rows: list[Any], calls: list[Any] | None = None
) -> httpx.AsyncClient:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(_TENANT, "u-1", roles)

    async def session() -> AsyncIterator[Any]:
        stub = MagicMock()

        async def execute(statement: Any, params: Any = None) -> list[Any]:
            if calls is not None:
                calls.append(params)
            return rows

        stub.execute = AsyncMock(side_effect=execute)
        yield stub

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    app = create_app(settings, session_lookup=lookup, clock=lambda: _NOW)
    app.dependency_overrides[get_tenant_session] = session
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies={SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN},
        headers={"Origin": "http://test", CSRF_HEADER: _TOKEN},
    )


def _row(source: str, minutes_ago: int | None, status: str | None) -> SimpleNamespace:
    last = _NOW - timedelta(minutes=minutes_ago) if minutes_ago is not None else None
    return SimpleNamespace(source=source, last_success=last, last_status=status)


@pytest.mark.req("REQ-013")
@pytest.mark.parametrize(
    ("minutes_ago", "status", "expected"),
    [
        (5, "success", "ok"),
        (60, "success", "ok"),
        (70, "success", "stale"),
        (5, "failed", "failed"),
        (None, "failed", "failed"),
        (None, None, "not_connected"),
    ],
)
def test_req013_classify_marks_failed_stale_and_missing_sources(
    minutes_ago: int | None, status: str | None, expected: str
) -> None:
    last = _NOW - timedelta(minutes=minutes_ago) if minutes_ago is not None else None
    assert classify(last, status, _NOW)[0] == expected


@pytest.mark.req("REQ-013")
def test_req013_a_stale_source_has_a_text_message_with_its_age() -> None:
    assert "70 minutes" in classify(_NOW - timedelta(minutes=70), "success", _NOW)[1]


@pytest.mark.req("REQ-013")
async def test_req013_returns_one_entry_per_source_for_the_active_tenant() -> None:
    calls: list[Any] = []
    rows = [_row("jira", 5, "success"), _row("moco", 70, "success")]
    async with _client(("management",), rows, calls) as http:
        response = await http.get("/api/freshness")

    assert response.status_code == 200
    body = response.json()
    assert [(e["source"], e["status"]) for e in body] == [("jira", "ok"), ("moco", "stale")]
    assert body[1]["lastSuccessAt"] == "2026-02-01T10:50:00+00:00"
    assert calls == [{"tenant_id": _TENANT}]


@pytest.mark.req("REQ-013")
async def test_req013_a_source_without_a_sync_has_no_time() -> None:
    async with _client(("admin",), [_row("github", None, None)]) as http:
        body = (await http.get("/api/freshness")).json()

    assert body[0]["lastSuccessAt"] is None
    assert body[0]["status"] == "not_connected"


@pytest.mark.req("REQ-013")
@pytest.mark.parametrize("roles", [("employee",), ()])
async def test_req013_other_roles_get_403(roles: tuple[str, ...]) -> None:
    async with _client(roles, []) as http:
        assert (await http.get("/api/freshness")).status_code == 403


_SEEDED = ((_TENANT, "moco"), ("ew-tec", "jira"))
_PAIRS = "(tenant_id, source) IN (('code-invention', 'moco'), ('ew-tec', 'jira'))"


def _remove_seeded(conn: Any) -> None:
    conn.execute(text(f"DELETE FROM app.sync_run WHERE {_PAIRS}"))  # noqa: S608
    conn.execute(text(f"DELETE FROM app.connector WHERE {_PAIRS}"))  # noqa: S608


@pytest.fixture
def seeded_sources(migrated_url: str) -> Iterator[str]:  # noqa: F811
    owner = create_engine(migrated_url)
    try:
        with owner.begin() as conn:
            _remove_seeded(conn)
            for tenant, source in _SEEDED:
                conn.execute(
                    text(
                        "INSERT INTO app.connector (tenant_id, source, enabled)"
                        " VALUES (:t, :s, true)"
                    ),
                    {"t": tenant, "s": source},
                )
                conn.execute(
                    text(
                        "INSERT INTO app.sync_run (tenant_id, source, job_type, ended_at, status)"
                        " VALUES (:t, :s, 'incremental', now(), 'success')"
                    ),
                    {"t": tenant, "s": source},
                )
        yield migrated_url
    finally:
        with owner.begin() as conn:
            _remove_seeded(conn)
        owner.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-013")
async def test_req013_a_user_sees_only_the_sources_of_the_active_tenant(
    seeded_sources: str,
) -> None:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(_TENANT, "u-1", ("management",))

    engine = create_async_engine(role_url(seeded_sources, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    app = create_app(settings, engine=engine, session_lookup=lookup)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            cookies={SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN},
            headers={"Origin": "http://test", CSRF_HEADER: _TOKEN},
        ) as http:
            body = (await http.get("/api/freshness")).json()
    finally:
        await engine.dispose()

    assert [e["source"] for e in body] == ["moco"]
    assert body[0]["status"] == "ok"
