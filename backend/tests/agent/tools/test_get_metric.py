"""get_metric tool: tenant scope, definition version and freshness (REQ-037, REQ-036, REQ-019)."""

from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.agent.tools import get_metric as tool_module
from aiad.agent.tools.get_metric import build_get_metric_tool, get_metric
from aiad.metrics import compiler
from aiad.metrics.compiler import Compiled
from aiad.metrics.refresh import refresh_hours
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import role_url

pytestmark = pytest.mark.integration

T, OTHER = "futurebrains", "ew-tec"
NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
P1, P2, OP = (f"00000000-0000-0000-0000-0000000000{n}" for n in (21, 22, 23))
PERSON, OPERSON = "00000000-0000-0000-0000-000000000031", "00000000-0000-0000-0000-000000000032"
AP, OAP = "00000000-0000-0000-0000-000000000041", "00000000-0000-0000-0000-000000000042"

_SEED = f"""
INSERT INTO core.person (id, tenant_id, name) VALUES ('{PERSON}', :t, 'Person A'),
  ('{OPERSON}', :o, 'Other Person');
INSERT INTO core.project (id, tenant_id, source, source_id, name) VALUES
  ('{P1}', :t, 'moco', 'p1', 'Synthetic P1'), ('{P2}', :t, 'moco', 'p2', 'Synthetic P2'),
  ('{OP}', :o, 'moco', 'p1', 'Other Project'),
  ('{AP}', :t, 'asana', 'a1', 'Synthetic Asana'), ('{OAP}', :o, 'asana', 'a1', 'Other Asana');
INSERT INTO core.work_item (tenant_id, source, source_id, completed, due_date) VALUES
  (:t, 'asana', 'w1', false, current_date - 2), (:t, 'asana', 'w2', false, NULL),
  (:t, 'asana', 'w3', true, NULL), (:o, 'asana', 'w1', false, NULL);
INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)
  SELECT w.tenant_id, w.id, p.id FROM core.work_item w
  JOIN core.project p ON p.tenant_id = w.tenant_id AND p.source = 'asana';
INSERT INTO core.time_entry
  (tenant_id, source, source_id, person_id, project_id, entry_date, hours, billable) VALUES
  (:t, 'moco', 't1', '{PERSON}', '{P1}', '2026-01-05', 8, true),
  (:t, 'moco', 't2', '{PERSON}', '{P2}', '2026-01-06', 2, false),
  (:o, 'moco', 't1', '{OPERSON}', '{OP}', '2026-01-05', 5, true);
INSERT INTO core.deal (tenant_id, source, source_id, name, pipeline, stage, stage_label,
  stage_position, status, amount) VALUES
  (:t, 'hubspot', 'd1', 'Deal 1', 'sales', 's2', 'Alpha stage', 2, 'open', 100),
  (:t, 'hubspot', 'd2', 'Deal 2', 'sales', 's1', 'Zulu stage', 1, 'open', 50),
  (:o, 'hubspot', 'd1', 'Other Deal', 'sales', 's1', 'Zulu stage', 1, 'open', 7)
"""  # noqa: S608
_CLEAN = (
    "DELETE FROM app.sync_run WHERE tenant_id = :t AND source = 'moco'",
    "DELETE FROM app.connector WHERE tenant_id = :t AND source = 'moco'",
    "DELETE FROM curated.agg_hours_daily",
    "DELETE FROM curated.agg_capacity_daily",
    "DELETE FROM core.time_entry",
    "DELETE FROM core.deal",
    "DELETE FROM core.work_item_project",
    "DELETE FROM core.work_item",
    "DELETE FROM core.project",
    "DELETE FROM core.person",
)
_CONNECTOR = "INSERT INTO app.connector (tenant_id, source, enabled) VALUES (:t, 'moco', true)"
_SYNC = (
    "INSERT INTO app.sync_run (tenant_id, source, job_type, ended_at, status)"
    " VALUES (:t, 'moco', 'incremental', :at, 'success')"
)
OpenSession = Callable[[], AbstractAsyncContextManager[AsyncSession]]


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    engine = create_engine(migrated_url)

    def clean() -> None:
        with engine.begin() as conn:
            for sql in _CLEAN:
                conn.execute(text(sql), {"t": T})

    clean()
    with engine.begin() as conn:
        for statement in _SEED.split(";"):
            conn.execute(text(statement), {"t": T, "o": OTHER})
    yield engine
    clean()
    engine.dispose()


@pytest.fixture
async def app(migrated_url: str, owner: Engine) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    worker = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=1)
    for tenant in (T, OTHER):
        await run_job(worker, tenant, lambda s: refresh_hours(s, NOW.date()))
    await worker.dispose()
    engine = create_async_engine(role_url(migrated_url, "aiad_app"), pool_size=2)
    yield engine
    await engine.dispose()


def _opener(engine: AsyncEngine, roles: tuple[str, ...] = ("management",)) -> OpenSession:
    @asynccontextmanager
    async def open_session() -> AsyncIterator[AsyncSession]:
        async with tenant_session(engine, TenantContext(T, "u-1", roles)) as session:
            yield session

    return open_session


async def _run(
    engine: AsyncEngine, roles: tuple[str, ...] = ("management",), **args: Any
) -> dict[str, Any]:
    async with _opener(engine, roles)() as session:
        return await get_metric(session, T, now=NOW, **args)


@pytest.mark.req("REQ-037")
async def test_req037_only_rows_of_the_users_tenant_return(app: AsyncEngine) -> None:
    result = await _run(app, metric="hours", dimensions=["project"], period="2026-01")

    # A row starts with the name and ends with the ID: the model shows one and filters by the other.
    assert [c["name"] for c in result["columns"]] == ["project", "hours", "project_id"]
    assert {row[0] for row in result["rows"]} == {"Synthetic P1", "Synthetic P2"}
    assert {row[-1] for row in result["rows"]} == {P1, P2}
    assert OP not in str(result["rows"]) and "Other Project" not in str(result["rows"])


@pytest.mark.req("REQ-037")
async def test_req037_the_tool_total_leaves_out_the_other_tenant(app: AsyncEngine) -> None:
    tool = build_get_metric_tool(_opener(app), T, lambda: NOW)

    result = await tool.ainvoke({"metric": "hours", "period": "2026-01"})

    assert [float(v) for v in result["rows"][0]] == [10.0]  # not 15


@pytest.mark.req("REQ-037")
async def test_req037_a_user_without_management_gets_no_rows(app: AsyncEngine) -> None:
    result = await _run(app, ("admin",), metric="hours", period="2026-01")

    assert [float(v) for v in result["rows"][0]] == [0.0]


@pytest.mark.req("REQ-036")
async def test_req036_result_carries_freshness_and_no_definition_status(
    app: AsyncEngine, owner: Engine
) -> None:
    with owner.begin() as conn:
        conn.execute(text(_CONNECTOR), {"t": T})
        conn.execute(text(_SYNC), {"t": T, "at": NOW - timedelta(minutes=5)})

    result = await _run(app, metric="billable_ratio", period="2026-01")

    assert not {"definitionVersion", "definitionStatus", "draftDefinition"} & set(result)
    assert result["freshness"][0]["source"] == "moco"
    assert result["freshness"][0]["status"] == "ok"
    assert result["freshness"][0]["lastSuccessAt"] == (NOW - timedelta(minutes=5)).isoformat()


@pytest.mark.req("REQ-036")
async def test_req036_a_source_without_a_connector_is_reported_as_not_connected(
    app: AsyncEngine,
) -> None:
    result = await _run(app, metric="billable_ratio", period="2026-01")

    assert result["freshness"][0]["status"] == "not_connected"  # no connector row


@pytest.mark.req("REQ-019")
async def test_req019_a_deferred_metric_is_refused_with_an_error(app: AsyncEngine) -> None:
    result = await _run(app, metric="revenue")

    assert "deferred" in result["error"]
    assert "rows" not in result


@pytest.mark.req("REQ-037")
async def test_req037_a_bad_filter_is_refused_and_the_session_stays_usable(
    app: AsyncEngine,
) -> None:
    async with _opener(app)() as session:
        bad = await get_metric(session, T, "hours", filters={"person": "not-a-uuid"}, now=NOW)
        good = await get_metric(session, T, "hours", period="2026-01", now=NOW)

    assert "error" in bad
    assert "rows" in good


async def _current_user(session: AsyncSession) -> str:
    return str((await session.execute(text("SELECT current_user"))).scalar_one())


@pytest.mark.req("REQ-037")
async def test_req037_the_role_is_aiad_app_after_a_success_and_after_a_sql_failure(
    app: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = compiler.compile_query

    def failing(*args: Any, **kwargs: Any) -> Compiled:
        compiled = real(*args, **kwargs)
        return Compiled(
            compiled.metric,
            "SELECT 1 FROM curated.no_such_view",
            {},
            compiled.columns,
            compiled.notes,
        )

    async with _opener(app)() as session:
        await get_metric(session, T, "hours", period="2026-01", now=NOW)
        after_success = await _current_user(session)
        monkeypatch.setattr(tool_module, "compile_query", failing, raising=True)
        with pytest.raises(Exception, match="no_such_view"):
            await get_metric(session, T, "hours", period="2026-01", now=NOW)
        after_failure = await _current_user(session)
        monkeypatch.setattr(tool_module, "compile_query", real)
        good = await get_metric(session, T, "hours", period="2026-01", now=NOW)

    assert after_success == "aiad_app"
    assert after_failure == "aiad_app"  # the savepoint rollback undid SET LOCAL ROLE
    assert "rows" in good


@pytest.mark.req("REQ-037")
async def test_req037_a_deal_metric_gives_the_stages_in_pipeline_order_without_the_position(
    app: AsyncEngine,
) -> None:
    result = await _run(app, metric="open_deal_value", dimensions=["stage"])

    # Name, value and ID: the position column gave the order and is not part of a row.
    assert [c["name"] for c in result["columns"]] == ["stage", "open_deal_value", "stage_id"]
    assert [(row[0], float(row[1])) for row in result["rows"]] == [
        ("Zulu stage", 50.0),
        ("Alpha stage", 100.0),
    ]
    assert all(len(row) == 3 for row in result["rows"])
    assert result["freshness"][0]["source"] == "hubspot"
    refused = await _run(app, metric="open_deals", period="2026-01")
    assert refused["error"].startswith("Query not allowed")


@pytest.mark.req("REQ-077")
@pytest.mark.req("REQ-098")
async def test_req098_a_task_metric_gives_counts_and_project_names_only(app: AsyncEngine) -> None:
    result = await _run(app, metric="task_status", dimensions=["project"])

    names = ["project", "open_tasks", "overdue_tasks", "completed_tasks", "project_id"]
    assert [c["name"] for c in result["columns"]] == names
    # The tasks of the other tenant do not count, and no task name is part of a row.
    rows = [[str(value) for value in row] for row in result["rows"]]
    assert rows == [["Synthetic Asana", "2", "1", "1", AP]]
    assert result["freshness"][0]["source"] == "asana"


@pytest.mark.req("REQ-037")
@pytest.mark.req("REQ-077")
async def test_req077_the_tool_refuses_the_absence_days(app: AsyncEngine) -> None:
    refusal = {"error": "Query not allowed: absence_days is not available in the chat"}

    assert await _run(app, metric="absence_days") == refusal
    assert await _run(app, metric="absence_days", dimensions=["person"]) == refusal
    assert await _run(app, metric="absence_days", period="2026-01") == refusal
