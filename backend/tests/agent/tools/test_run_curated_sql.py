"""run_curated_sql against PostgreSQL 16: roles, read-only, timeout, row cap (REQ-037, REQ-067)."""

import json
import time
from collections.abc import AsyncIterator, Iterator

import psycopg
import pytest
import pytest_asyncio
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.agent.sql_guard import SqlRejectedError
from aiad.agent.tools.run_curated_sql import (
    SqlTimeoutError,
    build_run_curated_sql_tool,
    run_curated_sql,
)
from aiad.tenancy.context import TenantContext
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration

ONE, TWO = "sqltool-one", "sqltool-two"
TIMEOUT_MS, ROW_CAP = 10_000, 5_000
PIPELINE = "SELECT sum(deal_count)::bigint AS deals FROM v_pipeline"


def _no_guard(sql: str) -> None:
    """Stands in for a failed sqlglot check: the database defences must hold alone."""


def _context(tenant: str = ONE, roles: tuple[str, ...] = ("management",)) -> TenantContext:
    return TenantContext(tenant, "sqltool-user", roles)


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    """Superuser engine that seeds synthetic deals for two tenants and removes them again."""
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        for tenant, deals in ((ONE, 2), (TWO, 1)):
            conn.execute(
                text(
                    "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
                    " VALUES (:t, :t, 'live', false) ON CONFLICT DO NOTHING"
                ),
                {"t": tenant},
            )
            for n in range(deals):
                conn.execute(
                    text(
                        "INSERT INTO core.deal (tenant_id, source, source_id, name, amount)"
                        " VALUES (:t, 'test', :s, 'Synthetic deal', 100)"
                    ),
                    {"t": tenant, "s": str(n)},
                )
    yield engine
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM core.deal WHERE tenant_id LIKE 'sqltool-%'"))
        conn.execute(text("DELETE FROM app.tenant WHERE tenant_id LIKE 'sqltool-%'"))
    engine.dispose()


@pytest_asyncio.fixture
async def app_engine(migrated_url: str, owner: Engine) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    # One pooled connection: a connection left in a bad state would serve the next test.
    engine = create_async_engine(
        role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"), pool_size=1, max_overflow=0
    )
    yield engine
    await engine.dispose()


async def _run(engine: AsyncEngine, sql: str, **kwargs: object) -> list[tuple[object, ...]]:
    options = {"timeout_ms": TIMEOUT_MS, "row_cap": ROW_CAP, **kwargs}
    return (await run_curated_sql(engine, _context(), sql, **options)).rows  # type: ignore[arg-type]


@pytest.mark.req("REQ-037")
@pytest.mark.req("REQ-066")
async def test_req037_req066_query_runs_under_the_asking_tenant(app_engine: AsyncEngine) -> None:
    one = await run_curated_sql(
        app_engine, _context(ONE), PIPELINE, timeout_ms=TIMEOUT_MS, row_cap=ROW_CAP
    )
    two = await _run_as(app_engine, TWO)
    no_role = await _run_as(app_engine, ONE, roles=("admin",))
    assert one.columns == ["deals"]
    assert (one.rows, two, no_role) == ([(2,)], [(1,)], [(None,)])  # RLS: tenant and role


async def _run_as(
    engine: AsyncEngine, tenant: str, roles: tuple[str, ...] = ("management",)
) -> list[tuple[object, ...]]:
    result = await run_curated_sql(
        engine, _context(tenant, roles), PIPELINE, timeout_ms=TIMEOUT_MS, row_cap=ROW_CAP
    )
    return result.rows


@pytest.mark.req("REQ-037")
async def test_req037_two_statements_fail_at_the_driver_and_nothing_runs(
    app_engine: AsyncEngine,
) -> None:
    sql = "SELECT 1; SET ROLE aiad_app"  # sqlglot bypassed
    with pytest.raises(psycopg.Error, match="multiple commands"):
        await _run(app_engine, sql, guard=_no_guard)
    await _assert_connection_is_clean(app_engine)


async def _assert_connection_is_clean(engine: AsyncEngine) -> None:
    """The one pooled connection is back as aiad_app with no tenant setting and no open work."""
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT current_user, current_setting('app.tenant_id', true), pg_sleep(0)")
            )
        ).one()
    assert (row[0], row[1] or "") == ("aiad_app", "")


@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-067")
async def test_req066_req067_set_config_is_rejected_by_the_guard_and_by_postgres(
    app_engine: AsyncEngine,
) -> None:
    sql = "SELECT set_config('app.tenant_id', 'other', true)"
    with pytest.raises(SqlRejectedError):
        await _run(app_engine, sql)
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="permission denied"):
        await _run(app_engine, sql, guard=_no_guard)


@pytest.mark.req("REQ-037")
@pytest.mark.req("REQ-067")
@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO curated.agg_issue_daily (tenant_id, day) VALUES ('x', now())",
        "DELETE FROM core.deal",
        "SELECT * FROM core.deal",
        "SELECT * FROM app.session",
        "CREATE TEMP TABLE x (a int)",
    ],
)
async def test_req037_req067_writes_and_reads_outside_curated_are_rejected(
    app_engine: AsyncEngine, sql: str
) -> None:
    with pytest.raises(SqlRejectedError):
        await _run(app_engine, sql)
    with pytest.raises(psycopg.Error):  # permission denied or read-only transaction
        await _run(app_engine, sql, guard=_no_guard)


@pytest.mark.req("REQ-037")
async def test_req037_transaction_is_read_only(app_engine: AsyncEngine) -> None:
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        await _run(app_engine, "SELECT 1 INTO TEMP x", guard=_no_guard)


@pytest.mark.req("REQ-037")
async def test_req037_query_stops_at_the_timeout(app_engine: AsyncEngine) -> None:
    sql = "SELECT count(*) FROM generate_series(1, 100000000000)"  # allowed, never ends
    started = time.monotonic()
    with pytest.raises(SqlTimeoutError):
        await _run(app_engine, sql, timeout_ms=500)
    assert time.monotonic() - started < 5


@pytest.mark.req("REQ-037")
@pytest.mark.parametrize(("count", "truncated"), [(6000, True), (5000, False), (10, False)])
async def test_req037_rows_are_capped_with_a_truncation_flag(
    app_engine: AsyncEngine, count: int, truncated: bool
) -> None:
    result = await run_curated_sql(
        app_engine,
        _context(),
        f"SELECT g FROM generate_series(1, {count}) AS g",  # noqa: S608
        timeout_ms=TIMEOUT_MS,
        row_cap=ROW_CAP,
    )
    assert (len(result.rows), result.truncated) == (min(count, ROW_CAP), truncated)


@pytest.mark.req("REQ-037")
async def test_req037_tool_returns_json_and_turns_failures_into_messages(
    app_engine: AsyncEngine,
) -> None:
    tool = build_run_curated_sql_tool(
        app_engine, _context(), timeout_ms=TIMEOUT_MS, row_cap=ROW_CAP
    )
    ok = json.loads(await tool.ainvoke({"sql": PIPELINE}))
    rejected = await tool.ainvoke({"sql": "SELECT * FROM core.person"})
    timed_out = build_run_curated_sql_tool(app_engine, _context(), timeout_ms=300, row_cap=1)
    slow = await timed_out.ainvoke({"sql": "SELECT count(*) FROM generate_series(1, 10000000000)"})
    assert ok == {"columns": ["deals"], "rows": [[2]], "truncated": False}
    assert "only schema curated" in rejected
    assert "longer than 300 ms" in slow


@pytest.mark.req("REQ-037")
async def test_req037_early_stop_ends_cleanly_without_reading_the_whole_result(
    app_engine: AsyncEngine,
) -> None:
    started = time.monotonic()
    result = await run_curated_sql(
        app_engine,
        _context(),
        "SELECT generate_series(1, 100000000000)",  # a select-list SRF streams; FROM would not
        timeout_ms=TIMEOUT_MS,
        row_cap=100,
    )
    assert (len(result.rows), result.truncated) == (100, True)
    assert time.monotonic() - started < 5
    await _assert_connection_is_clean(app_engine)


@pytest.mark.req("REQ-037")
async def test_req037_huge_values_stop_at_the_byte_cap(app_engine: AsyncEngine) -> None:
    value = "x" * 1000
    result = await run_curated_sql(
        app_engine,
        _context(),
        f"SELECT g, concat('{value}', g) FROM generate_series(1, 5000) AS g",  # noqa: S608
        timeout_ms=TIMEOUT_MS,
        row_cap=ROW_CAP,
        max_bytes=100_000,
    )
    assert result.truncated
    assert 0 < len(result.rows) < 100
    await _assert_connection_is_clean(app_engine)
