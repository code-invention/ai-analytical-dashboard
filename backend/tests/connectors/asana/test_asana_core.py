"""Asana projects in core.project, on the tenant session (RLS); synthetic data only."""

# ruff: noqa: F811

from collections.abc import Iterator, Sequence
from datetime import date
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
from sync.conftest import TENANT, worker_engine  # noqa: F401

DESCRIPTION = ConnectorDescription("asana", mapping.ALLOWLISTS)
CLIENT = "00000000-0000-0000-0000-0000000000c1"


def _project(gid: str, name: str | None = "Synthetic Asana Project", **extra: Any) -> RawRecord:
    raw = {"gid": gid, "name": name, "archived": False, "start_on": "2026-03-01", "due_on": None}
    return RawRecord("project", gid, mapping.map_project({**raw, **extra}))


def _task(gid: str, project: str) -> RawRecord:
    raw = {"gid": gid, "memberships": [{"project": {"gid": project}, "section": {"name": "S"}}]}
    return RawRecord("task", gid, mapping.map_task(raw, [project]))


@pytest.fixture(autouse=True)
def _clean(migrated_url: str) -> Iterator[None]:
    def wipe() -> None:
        engine = create_engine(migrated_url)
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM core.source_ref WHERE tenant_id = :t"), {"t": TENANT})
            conn.execute(text("DELETE FROM core.project WHERE tenant_id = :t"), {"t": TENANT})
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
    assert written == 2
    rows = _rows(migrated_url, PROJECTS, t=TENANT)
    assert [r[:5] for r in rows] == [
        ("1001", "Synthetic Alpha", "active", date(2026, 3, 1), date(2026, 6, 30)),
        ("1002", "Synthetic Beta", "inactive", date(2026, 3, 1), None),
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-098")
async def test_req098_a_task_never_reaches_core(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _page(worker_engine, [_project("1001"), _task("5001", "1001"), _task("5002", "1001")])
    tables = ("core.issue", "core.task", "core.sprint", "core.person")
    for table in tables:
        sql = f"SELECT count(*) FROM {table} WHERE tenant_id = :t"  # noqa: S608
        assert _rows(migrated_url, sql, t=TENANT) == [(0,)]
    raw = "SELECT entity, count(*) FROM raw.record WHERE source = 'asana' GROUP BY 1 ORDER BY 1"
    assert _rows(migrated_url, raw) == [("project", 1), ("task", 2)]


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
