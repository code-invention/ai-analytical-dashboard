"""Asana projects and tasks in core, on the tenant session (RLS); synthetic data only."""

# ruff: noqa: F811

import importlib.util
from collections.abc import Iterator, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.connectors.asana import mapping
from aiad.connectors.asana.core_mapping import map_asana
from aiad.sync.contract import ConnectorDescription, RawRecord
from aiad.sync.hooks import HOOKS, LINK_SOURCES
from aiad.sync.raw_writer import write_raw
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, worker_engine  # noqa: F401

DESCRIPTION = ConnectorDescription("asana", mapping.ALLOWLISTS)
CLIENT = "00000000-0000-0000-0000-0000000000c1"


def _project(gid: str, name: str | None = "Synthetic Asana Project", **extra: Any) -> RawRecord:
    raw = {"gid": gid, "name": name, "archived": False, "start_on": "2026-03-01", "due_on": None}
    return RawRecord("project", gid, mapping.map_project({**raw, **extra}))


def _task(gid: str, *projects: str, **extra: Any) -> RawRecord:
    raw = {"gid": gid, "projects": [{"gid": project} for project in projects], **extra}
    return RawRecord("task", gid, mapping.map_task(raw, projects))


@pytest.fixture(autouse=True)
def _clean(migrated_url: str) -> Iterator[None]:
    def wipe() -> None:
        engine = create_engine(migrated_url)
        with engine.begin() as conn:
            for table in ("source_ref", "work_item_project", "work_item", "project"):
                conn.execute(text(f"DELETE FROM core.{table} WHERE tenant_id = :t"), {"t": TENANT})  # noqa: S608
            conn.execute(text("DELETE FROM core.client WHERE tenant_id = :t"), {"t": TENANT})
            conn.execute(
                text("DELETE FROM raw.record WHERE tenant_id = :t AND source = 'asana'"),
                {"t": TENANT},
            )
        engine.dispose()

    wipe()
    yield
    wipe()


async def _page(engine: AsyncEngine, records: Sequence[RawRecord]) -> int:
    async def job(session: AsyncSession) -> int:
        await write_raw(session, TENANT, DESCRIPTION, records)
        return await map_asana(session, TENANT, records)

    return await run_job(engine, TENANT, job)


def _rows(url: str, sql: str, **params: Any) -> list[Any]:
    engine = create_engine(url)
    with engine.connect() as conn:
        found = [tuple(r) for r in conn.execute(text(sql), params)]
    engine.dispose()
    return found


PROJECTS = (
    "SELECT source_id, name, status, start_date, end_date, client_id FROM core.project"
    " WHERE tenant_id = :t AND source = 'asana' ORDER BY source_id"
)
WORK_ITEMS = (
    "SELECT source_id, kind, completed, completed_at, created_at, due_date FROM core.work_item"
    " WHERE tenant_id = :t AND source = 'asana' ORDER BY source_id"
)
LINKS = (
    "SELECT w.source_id, p.source_id FROM core.work_item_project l"
    " JOIN core.work_item w ON w.id = l.work_item_id JOIN core.project p ON p.id = l.project_id"
    " WHERE l.tenant_id = :t ORDER BY 1, 2"
)


@pytest.mark.integration
@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-016")
async def test_req098_req016_an_imported_project_is_in_core_with_name_status_and_dates(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    written = await _page(
        worker_engine,
        [
            _project("1001", "Synthetic Alpha", due_on="2026-06-30"),
            _project("1002", "Synthetic Beta", archived=True),
            _task("5001", "1001"),
        ],
    )
    assert written == 3
    rows = _rows(migrated_url, PROJECTS, t=TENANT)
    assert [r[:5] for r in rows] == [
        ("1001", "Synthetic Alpha", "active", date(2026, 3, 1), date(2026, 6, 30)),
        ("1002", "Synthetic Beta", "inactive", date(2026, 3, 1), None),
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-016")
async def test_req098_req016_a_task_is_a_work_item_with_its_projects_and_never_an_issue(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    done = {
        "resource_subtype": "milestone",
        "completed": True,
        "completed_at": "2026-04-02T08:30:00.000Z",
        "created_at": "2026-03-01T10:15:00.000Z",
        "due_on": "2026-04-01",
    }
    await _page(
        worker_engine,
        [_project("1001"), _project("1002"), _task("5001", "1001", "1002", **done), _task("5002")],
    )
    assert _rows(migrated_url, WORK_ITEMS, t=TENANT) == [
        (
            "5001",
            "milestone",
            True,
            datetime(2026, 4, 2, 8, 30, tzinfo=UTC),
            datetime(2026, 3, 1, 10, 15, tzinfo=UTC),
            date(2026, 4, 1),
        ),
        ("5002", None, False, None, None, None),
    ]
    assert _rows(migrated_url, LINKS, t=TENANT) == [("5001", "1001"), ("5001", "1002")]
    # The Jira figures read core.issue without a source filter: no Asana task goes there.
    for table in ("core.issue", "core.task", "core.sprint", "core.person"):
        sql = f"SELECT count(*) FROM {table} WHERE tenant_id = :t"  # noqa: S608
        assert _rows(migrated_url, sql, t=TENANT) == [(0,)]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_the_same_page_twice_changes_no_row_count(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    page = [_project("1001"), _task("5001", "1001"), _task("5002", "1001")]
    await _page(worker_engine, page)
    await _page(worker_engine, page)
    assert len(_rows(migrated_url, WORK_ITEMS, t=TENANT)) == 2
    assert _rows(migrated_url, LINKS, t=TENANT) == [("5001", "1001"), ("5002", "1001")]


@pytest.mark.integration
@pytest.mark.req("REQ-098")
async def test_req098_a_changed_task_takes_its_new_state_and_loses_a_project_that_it_left(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_project("1001"), _project("1002"), _task("5001", "1001", "1002")])
    await _page(worker_engine, [_task("5001", "1002", completed=True, due_on="2026-05-05")])
    assert [r[:3] for r in _rows(migrated_url, WORK_ITEMS, t=TENANT)] == [("5001", None, True)]
    assert _rows(migrated_url, LINKS, t=TENANT) == [("5001", "1002")]


@pytest.mark.integration
@pytest.mark.req("REQ-098")
async def test_req098_a_task_gets_the_link_to_a_project_when_the_run_reaches_that_project(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    # A run reads project 1001 and its tasks first. Project 1002 is not in core yet.
    await _page(worker_engine, [_project("1001"), _task("5001", "1001", "1002")])
    assert _rows(migrated_url, LINKS, t=TENANT) == [("5001", "1001")]
    await _page(worker_engine, [_project("1002"), _task("5001", "1001", "1002")])
    assert _rows(migrated_url, LINKS, t=TENANT) == [("5001", "1001"), ("5001", "1002")]


@pytest.mark.integration
@pytest.mark.req("REQ-098")
async def test_req098_a_bad_time_or_date_of_a_task_is_unknown(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    bad = {
        "completed": "yes",
        "completed_at": "x",
        "created_at": "2026-03-01T10:15:00",
        "due_on": 5,
    }
    await _page(worker_engine, [_project("1001"), _task("5001", "1001", **bad)])
    assert _rows(migrated_url, WORK_ITEMS, t=TENANT) == [("5001", None, False, None, None, None)]


def _backfill_of_0068() -> tuple[str, ...]:
    path = Path(__file__).parents[3] / "migrations" / "versions" / "0068_work_item.py"
    spec = importlib.util.spec_from_file_location("migration_0068", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    statements: tuple[str, ...] = module.BACKFILL
    return statements


@pytest.mark.integration
@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-016")
async def test_req098_migration_0068_fills_core_from_the_stored_tasks_as_the_mapper_does(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    done = {
        "completed": True,
        "completed_at": "2026-03-04T08:00:00.000Z",
        "created_at": "2026-03-01T10:15:00+02:00",
        "due_on": "2026-03-05",
        "resource_subtype": "milestone",
    }
    bad = {
        "completed": "yes",
        "completed_at": "x",
        "created_at": "2026-03-01T10:15:00",
        "due_on": "2026-02-30",
        "resource_subtype": 7,
    }
    # A project ID that is no text, and a project that is not in core, give no link.
    odd = RawRecord("task", "5003", {"project_gids": [7, "9999", "1002"], "completed": False})
    await _page(
        worker_engine,
        [
            _project("1001"),
            _project("1002"),
            _task("5001", "1001", "1002", **done),
            _task("5002", "1001", **bad),
            odd,
            _task("5004"),
        ],
    )
    mapped = (_rows(migrated_url, WORK_ITEMS, t=TENANT), _rows(migrated_url, LINKS, t=TENANT))
    assert [row[0] for row in mapped[0]] == ["5001", "5002", "5003", "5004"]
    assert mapped[1] == [("5001", "1001"), ("5001", "1002"), ("5002", "1001"), ("5003", "1002")]
    # The state before migration 0068: the tasks are in raw.record only.
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        for table in ("work_item_project", "work_item"):
            conn.execute(text(f"DELETE FROM core.{table} WHERE tenant_id = :t"), {"t": TENANT})  # noqa: S608
    owner.dispose()

    async def backfill(session: AsyncSession) -> None:
        for statement in _backfill_of_0068():
            await session.execute(text(statement))

    # The worker session limits the statements to the tenant of the test. A second run adds nothing.
    for _ in range(2):
        await run_job(worker_engine, TENANT, backfill)
        filled = (_rows(migrated_url, WORK_ITEMS, t=TENANT), _rows(migrated_url, LINKS, t=TENANT))
        assert filled == mapped


@pytest.mark.integration
@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-066")
def test_req098_the_backfill_of_0068_keeps_two_tenants_with_one_project_id_apart(
    migrated_url: str,
) -> None:
    """The migration runs as the owner, without row-level security, for every tenant at once."""
    owner = create_engine(migrated_url)
    seed = (
        "INSERT INTO core.project (tenant_id, source, source_id, name)"
        " VALUES (:t, 'asana', '1001', 'Synthetic Asana Project')",
        "INSERT INTO raw.record (tenant_id, source, entity, source_id, payload, payload_hash)"
        " VALUES (:t, 'asana', 'task', '5001', CAST(:p AS jsonb), 'h')",
    )
    wipe = (
        "DELETE FROM core.work_item_project WHERE tenant_id = :t",
        "DELETE FROM core.work_item WHERE tenant_id = :t",
        "DELETE FROM core.project WHERE tenant_id = :t AND source = 'asana'",
        "DELETE FROM raw.record WHERE tenant_id = :t AND source = 'asana'",
    )
    # The same task ID and project ID in both tenants; only the completed flag differs.
    payloads = {TENANT: '{"project_gids": ["1001"], "completed": true}'}
    payloads[OTHER_TENANT] = '{"project_gids": ["1001"], "completed": false}'
    links = (
        "SELECT w.tenant_id, w.completed, p.tenant_id FROM core.work_item_project l"
        " JOIN core.work_item w ON w.id = l.work_item_id JOIN core.project p ON p.id = l.project_id"
        " WHERE w.source_id = '5001' AND w.tenant_id IN (:a, :b) ORDER BY 1"
    )
    # The backfill reads the tasks of every tenant in the database. The transaction never
    # commits, so the test leaves no row behind, also not for a tenant of another test.
    with owner.connect() as conn:
        transaction = conn.begin()
        try:
            for tenant, payload in payloads.items():
                for statement in (*wipe, *seed):
                    conn.execute(text(statement), {"t": tenant, "p": payload})
            for statement in _backfill_of_0068():
                conn.execute(text(statement))
            found = [
                tuple(row) for row in conn.execute(text(links), {"a": TENANT, "b": OTHER_TENANT})
            ]
        finally:
            transaction.rollback()
    owner.dispose()
    # One work item and one link for each tenant, and each link stays inside its tenant.
    assert found == sorted(
        [(TENANT, True, TENANT), (OTHER_TENANT, False, OTHER_TENANT)], key=lambda row: row[0]
    )


@pytest.mark.integration
@pytest.mark.req("REQ-077")
def test_req077_a_work_item_has_no_column_for_a_name_a_text_or_a_person(migrated_url: str) -> None:
    sql = (
        "SELECT column_name FROM information_schema.columns WHERE table_schema = 'core'"
        " AND table_name = 'work_item' ORDER BY 1"
    )
    assert [r[0] for r in _rows(migrated_url, sql)] == [
        "completed",
        "completed_at",
        "created_at",
        "due_date",
        "id",
        "kind",
        "source",
        "source_id",
        "tenant_id",
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-016")
async def test_req016_a_second_import_updates_the_project_and_keeps_its_client_link(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_project("1001", "Synthetic Alpha")])
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO core.client (id, tenant_id, source, source_id, name)"
                " VALUES (:c, :t, 'aiad', 'synthetic-client', 'Synthetic Client')"
            ),
            {"c": CLIENT, "t": TENANT},
        )
        conn.execute(
            text(
                "UPDATE core.project SET client_id = :c WHERE tenant_id = :t AND source = 'asana'"
            ),
            {"c": CLIENT, "t": TENANT},
        )
    engine.dispose()
    await _page(worker_engine, [_project("1001", "Synthetic Alpha Renamed", archived=True)])
    (row,) = _rows(migrated_url, PROJECTS, t=TENANT)
    assert row[1:3] == ("Synthetic Alpha Renamed", "inactive")
    assert str(row[5]) == CLIENT


@pytest.mark.integration
@pytest.mark.req("REQ-098")
async def test_req098_a_project_without_a_name_is_skipped_and_a_bad_date_is_unknown(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    written = await _page(
        worker_engine,
        [_project("1001", None), _project("1002", "  ", due_on="x"), _project("1003", "Gamma")],
    )
    assert written == 1
    assert [r[0] for r in _rows(migrated_url, PROJECTS, t=TENANT)] == ["1003"]


@pytest.mark.req("REQ-017")
def test_req017_asana_feeds_the_link_suggestions_and_the_core_mapping() -> None:
    assert "asana" in LINK_SOURCES
    assert HOOKS["asana"].after_page is map_asana
    assert HOOKS["asana"].after_run is None


@pytest.mark.integration
@pytest.mark.req("REQ-098")
async def test_req098_an_undeclared_entity_is_an_error(worker_engine: AsyncEngine) -> None:
    # Not through `write_raw`: it refuses the entity before the mapping sees it.
    records = [RawRecord("user", "1", {})]
    with pytest.raises(ValueError, match="does not map"):
        await run_job(worker_engine, TENANT, lambda s: map_asana(s, TENANT, records))
