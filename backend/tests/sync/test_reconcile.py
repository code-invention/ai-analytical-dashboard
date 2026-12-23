"""Nightly reconciliation (AIAD-154, REQ-009, REQ-010, REQ-057, REQ-075). Synthetic data only."""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator, Iterator, Mapping
from contextlib import asynccontextmanager
from typing import Any
from unittest.mock import AsyncMock

import pytest
import respx
import structlog.testing
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.sync.access_check import AccessCheck
from aiad.sync.contract import ConnectorDescription, SyncPage
from aiad.sync.queue import Job
from aiad.sync.raw_writer import payload_hash
from aiad.sync.reconcile import MassDeleteStopped, make_reconcile_handler, run_reconcile
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import opened

T = "futurebrains"
OTHER = "ew-tec"
P1, P2, PERSON = (f"00000000-0000-0000-0000-{n:012d}" for n in (1, 2, 3))
PAGE_A, PAGE_B = "a" * 32, "b" * 32
FIELDS = frozenset({"name"})
TABLES = (
    "curated.agg_hours_daily",
    "core.source_ref",
    "core.link_suggestion",
    "core.document_chunk",
    "core.document",
    "core.time_entry",
    "core.issue_status_change",
    "core.issue",
    "core.sprint",
    "core.deal",
    "core.company",
    "core.work_item_project",
    "core.work_item",
    "core.project",
    "core.person_identity",
    "core.person",
    "raw.record",
    "app.excluded_page",
    "app.sync_run",
)
RAW_INSERT = (
    "INSERT INTO raw.record (tenant_id, source, entity, source_id, payload, payload_hash,"
    " synced_at) VALUES (:t, :s, :e, :i, '{}', 'h', now() - interval '1 hour')"
)


class Listing:
    def __init__(self, source: str, entities: tuple[str, ...], listed: Mapping[str, set[str]]):
        self._d = ConnectorDescription(source, {e: FIELDS for e in entities})
        self._listed = listed
        self.on_reconcile: Any = None

    def describe(self) -> ConnectorDescription:
        return self._d

    async def check_access(self) -> AccessCheck:
        return AccessCheck(True, None, None, ())

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        raise NotImplementedError

    def incremental(self, cursor: str | None, since: Any) -> AsyncIterator[SyncPage]:
        raise NotImplementedError

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        if self.on_reconcile:
            self.on_reconcile()
        return {k: frozenset(v) for k, v in self._listed.items()}

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        return {}


async def _reconcile(
    engine: AsyncEngine, source: str, listing: Listing, percent: int = 100, **kwargs: Any
) -> None:
    """The old tests delete most of small sets, so they run with the guard at 100 percent."""
    await run_reconcile(engine, T, source, opened(listing), max_delete_percent=percent, **kwargs)


def _exec(url: str, sql: str, **params: Any) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        for statement in sql.split(";"):
            if statement.strip():
                conn.execute(text(statement), params)
    engine.dispose()


def _col(url: str, sql: str, **params: Any) -> list[Any]:
    engine = create_engine(url)
    with engine.connect() as conn:
        rows = list(conn.execute(text(sql), params).scalars())
    engine.dispose()
    return rows


def _raw(url: str, source: str, entity: str, *ids: str) -> None:
    for i in ids:
        _exec(url, RAW_INSERT, t=T, s=source, e=entity, i=i)


@pytest.fixture(autouse=True)
def _clean(migrated_url: str) -> Iterator[None]:  # noqa: F811
    def wipe() -> None:
        for table in TABLES:
            sql = f"DELETE FROM {table} WHERE tenant_id IN (:t, :o)"  # noqa: S608
            _exec(migrated_url, sql, t=T, o=OTHER)

    wipe()
    yield
    wipe()


def _seed_moco(url: str) -> None:
    _exec(
        url,
        "INSERT INTO core.person (id, tenant_id, name) VALUES (:p, :t, 'Person');"
        "INSERT INTO core.person_identity (tenant_id, person_id, source, external_id)"
        " VALUES (:t, :p, 'moco', 'u1');"
        "INSERT INTO core.project (id, tenant_id, source, source_id, name) VALUES"
        " (:p1, :t, 'moco', 'p1', 'Keep'), (:p2, :t, 'moco', 'p2', 'Gone');"
        "INSERT INTO core.time_entry (tenant_id, source, source_id, person_id, project_id,"
        " entry_date, hours, billable) VALUES"
        " (:t, 'moco', 't1', :p, :p1, '2026-01-05', 8, true),"
        " (:t, 'moco', 't2', :p, :p2, '2026-01-05', 2, true),"
        " (:t, 'moco', 't3', :p, :p1, '2026-01-06', 1, true);"
        "INSERT INTO curated.agg_hours_daily (tenant_id, day, person_id, project_id, booked_hours,"
        " billable_hours) VALUES (:t, '2026-01-05', :p, :p2, 2, 2)",
        t=T,
        p=PERSON,
        p1=P1,
        p2=P2,
    )
    _raw(url, "moco", "project", "p1", "p2")
    _raw(url, "moco", "time_entry", "t1", "t2", "t3")
    _raw(url, "moco", "user", "u1")


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_deleted_records_leave_raw_core_and_aggregates(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_moco(migrated_url)
    listing = Listing(
        "moco",
        ("project", "time_entry", "user"),
        {"project": {"p1"}, "time_entry": {"t1", "t3"}, "user": {"u1"}},
    )
    await _reconcile(worker_engine, "moco", listing)
    raw = "SELECT source_id FROM raw.record WHERE source = 'moco' AND tenant_id = :t ORDER BY 1"
    assert _col(migrated_url, raw, t=T) == ["p1", "t1", "t3", "u1"]
    projects = "SELECT source_id FROM core.project WHERE tenant_id = :t ORDER BY 1"
    entries = "SELECT source_id FROM core.time_entry WHERE tenant_id = :t ORDER BY 1"
    assert _col(migrated_url, projects, t=T) == ["p1"]
    assert _col(migrated_url, entries, t=T) == ["t1", "t3"]
    # The curated rows are rebuilt from the kept time entries: 8 + 1 hours.
    agg = "SELECT sum(booked_hours)::int FROM curated.agg_hours_daily WHERE tenant_id = :t"
    assert _col(migrated_url, agg, t=T) == [9]
    run = "SELECT status || ':' || (counts->'project'->>'deleted') FROM app.sync_run"
    assert _col(migrated_url, run + " WHERE job_type = 'reconcile'") == ["success:1"]


@pytest.mark.integration
@pytest.mark.req("REQ-017")
async def test_req017_a_deleted_source_project_removes_its_links_and_suggestions(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_moco(migrated_url)
    registry = "00000000-0000-0000-0000-0000000000aa"  # entity_id is the registry record
    _exec(
        migrated_url,
        "INSERT INTO core.source_ref (tenant_id, entity_type, entity_id, source, source_id)"
        " VALUES (:t, 'project', :r, 'moco', 'p2'), (:t, 'project', :r, 'moco', 'p1');"
        "INSERT INTO core.link_suggestion (tenant_id, entity_type, entity_id, source, source_id,"
        " confidence, reason) VALUES (:t, 'project', :r, 'moco', 'p2', 0.9, 'Synthetic'),"
        " (:t, 'project', :r, 'moco', 'p1', 0.9, 'Synthetic')",
        t=T,
        r=registry,
    )
    listing = Listing("moco", ("project",), {"project": {"p1"}})
    await _reconcile(worker_engine, "moco", listing)
    for table in ("source_ref", "link_suggestion"):
        sql = f"SELECT source_id FROM core.{table} WHERE tenant_id = :t"  # noqa: S608
        assert _col(migrated_url, sql, t=T) == ["p1"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_deleted_user_removes_the_person_and_their_time(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_moco(migrated_url)
    listing = Listing("moco", ("user",), {"user": set()})
    await _reconcile(worker_engine, "moco", listing)
    assert _col(migrated_url, "SELECT id FROM core.person WHERE tenant_id = :t", t=T) == []
    assert _col(migrated_url, "SELECT 1 FROM core.time_entry WHERE tenant_id = :t", t=T) == []


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-006")
async def test_req009_a_deleted_hubspot_owner_and_company_leave_core_and_the_deal_stays(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _exec(
        migrated_url,
        "INSERT INTO core.person (id, tenant_id, name) VALUES (:p, :t, 'Owner'), (:k, :t, 'Kept');"
        "INSERT INTO core.person_identity (tenant_id, person_id, source, external_id) VALUES"
        " (:t, :p, 'hubspot', 'o1'), (:t, :k, 'hubspot', 'o2'), (:t, :k, 'moco', 'u2');"
        "INSERT INTO core.company (id, tenant_id, source, source_id, name)"
        " VALUES (:c, :t, 'hubspot', 'c1', 'Gone Co');"
        "INSERT INTO core.deal (tenant_id, source, source_id, name, company_id, owner_id)"
        " VALUES (:t, 'hubspot', 'd1', 'Deal', :c, :p)",
        t=T,
        p=PERSON,
        k=P1,
        c=P2,
    )
    _raw(migrated_url, "hubspot", "owner", "o1", "o2")
    _raw(migrated_url, "hubspot", "company", "c1")
    _raw(migrated_url, "hubspot", "deal", "d1")
    listing = Listing(
        "hubspot", ("owner", "company", "deal"), {"owner": set(), "company": set(), "deal": {"d1"}}
    )
    await _reconcile(worker_engine, "hubspot", listing)
    # The person with a MOCO identity stays; the one with no identity left goes.
    people = "SELECT name FROM core.person WHERE tenant_id = :t"
    assert _col(migrated_url, people, t=T) == ["Kept"]
    assert _col(migrated_url, "SELECT 1 FROM core.company WHERE tenant_id = :t", t=T) == []
    deal = "SELECT company_id::text || owner_id::text FROM core.deal WHERE tenant_id = :t"
    assert _col(migrated_url, deal, t=T) == [None]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-006")
async def test_req009_hubspot_stages_that_were_not_listed_stay_and_do_not_stop_the_reconcile(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    deals, stages = _ids("d", 10), ["p:s1", "p:s2", "p:s3"]
    entities = ("deal", "pipeline_stage")
    _raw(migrated_url, "hubspot", "deal", *deals)
    _raw(migrated_url, "hubspot", "pipeline_stage", *stages)
    # An empty list says that every stage is gone: the guard stops the run and deletes nothing.
    empty = Listing("hubspot", entities, {"deal": set(deals[1:]), "pipeline_stage": set()})
    await _stopped(worker_engine, "hubspot", empty)
    assert _raw_ids(migrated_url, "hubspot", "deal") == deals
    # HubSpot refused the pipelines read: the connector leaves the key out of its answer.
    refused = Listing("hubspot", entities, {"deal": set(deals[1:])})
    await _reconcile(worker_engine, "hubspot", refused, 20)
    assert _raw_ids(migrated_url, "hubspot", "deal") == deals[1:]
    assert _raw_ids(migrated_url, "hubspot", "pipeline_stage") == stages


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_off_moco_area_keeps_its_stored_records(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_moco(migrated_url)
    # Projects are off: the connector returns no "project" key, only time entries.
    listing = Listing("moco", ("project", "time_entry"), {"time_entry": {"t1", "t3"}})
    await _reconcile(worker_engine, "moco", listing)
    core = "SELECT source_id FROM core.project WHERE tenant_id = :t ORDER BY 1"
    assert _col(migrated_url, core, t=T) == ["p1", "p2"]
    raw = "SELECT source_id FROM raw.record WHERE entity = 'project' AND tenant_id = :t ORDER BY 1"
    assert _col(migrated_url, raw, t=T) == ["p1", "p2"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_failed_listing_deletes_nothing(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_moco(migrated_url)
    listing = Listing("moco", ("time_entry",), {"time_entry": set()})

    def boom() -> None:
        raise RuntimeError("source down")

    listing.on_reconcile = boom
    with pytest.raises(RuntimeError):
        await _reconcile(worker_engine, "moco", listing)
    assert len(_col(migrated_url, "SELECT 1 FROM core.time_entry WHERE tenant_id = :t", t=T)) == 3
    status = "SELECT status FROM app.sync_run WHERE job_type = 'reconcile' AND tenant_id = :t"
    assert _col(migrated_url, status, t=T) == ["failed"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_record_synced_during_the_listing_is_kept(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    listing = Listing("moco", ("time_entry",), {"time_entry": set()})
    listing.on_reconcile = lambda: _exec(
        migrated_url,
        "INSERT INTO raw.record (tenant_id, source, entity, source_id, payload, payload_hash)"
        " VALUES (:t, 'moco', 'time_entry', 'new', '{}', 'h')",
        t=T,
    )
    await _reconcile(worker_engine, "moco", listing)
    raw = "SELECT source_id FROM raw.record WHERE tenant_id = :t"
    assert _col(migrated_url, raw, t=T) == ["new"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_other_tenant_is_untouched(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _raw(migrated_url, "moco", "time_entry", "x")
    _exec(migrated_url, RAW_INSERT, t=OTHER, s="moco", e="time_entry", i="x")
    _exec(
        migrated_url,
        "INSERT INTO core.person (id, tenant_id, name) VALUES (:p, :o, 'Other');"
        "INSERT INTO core.project (id, tenant_id, source, source_id, name)"
        " VALUES (:p1, :o, 'moco', 'x', 'Other');"
        "INSERT INTO core.time_entry (tenant_id, source, source_id, person_id, project_id,"
        " entry_date, hours, billable) VALUES (:o, 'moco', 'x', :p, :p1, '2026-01-05', 1, true)",
        o=OTHER,
        p=PERSON,
        p1=P1,
    )
    listing = Listing("moco", ("time_entry",), {"time_entry": set()})
    await _reconcile(worker_engine, "moco", listing)
    raw = "SELECT tenant_id FROM raw.record WHERE source_id = 'x'"
    assert _col(migrated_url, raw) == [OTHER]
    core = "SELECT tenant_id FROM core.time_entry WHERE source_id = 'x'"
    assert _col(migrated_url, core) == [OTHER]


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_deselected_jira_project_issues_are_removed(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _exec(
        migrated_url,
        "INSERT INTO core.issue (tenant_id, source, source_id, issue_key, status, created_at)"
        " VALUES (:t, 'jira', '1', 'SYN-1', 'Open', now()),"
        " (:t, 'jira', '2', 'OLD-1', 'Open', now())",
        t=T,
    )
    _raw(migrated_url, "jira", "issue", "1", "2")
    # The connector lists only the selected project's issue.
    listing = Listing("jira", ("issue",), {"issue": {"1"}})
    await _reconcile(worker_engine, "jira", listing)
    keys = "SELECT issue_key FROM core.issue WHERE tenant_id = :t"
    assert _col(migrated_url, keys, t=T) == ["SYN-1"]
    raw = "SELECT source_id FROM raw.record WHERE source = 'jira' AND tenant_id = :t"
    assert _col(migrated_url, raw, t=T) == ["1"]


def _seed_pages(url: str) -> None:
    for page in (PAGE_A, PAGE_B):
        _exec(
            url,
            "INSERT INTO core.document (tenant_id, source, source_id, title)"
            " VALUES (:t, 'notion', :p, 'Page');"
            "INSERT INTO core.document_chunk (tenant_id, source, source_id, document_id,"
            " chunk_index, content) SELECT :t, 'notion', :p || CAST(chr(58) || '0' AS text), id,"
            " 0, 'text'"
            " FROM core.document WHERE source_id = :p AND tenant_id = :t",
            t=T,
            p=page,
        )
        _raw(url, "notion", "document", page)


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_excluded_page_leaves_raw_core_and_index(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_pages(migrated_url)
    # The connector skips excluded pages, so it lists only page B.
    listing = Listing("notion", ("document",), {"document": {PAGE_B}})
    await _reconcile(worker_engine, "notion", listing)
    docs = "SELECT source_id FROM core.document WHERE tenant_id = :t"
    chunks = "SELECT source_id FROM core.document_chunk WHERE tenant_id = :t"
    assert _col(migrated_url, docs, t=T) == [PAGE_B]
    assert _col(migrated_url, chunks, t=T) == [f"{PAGE_B}:0"]


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_page_excluded_while_the_job_runs_is_purged(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_pages(migrated_url)
    # The listing still names both pages; page A is excluded after the job started.
    listing = Listing("notion", ("document",), {"document": {PAGE_A, PAGE_B}})
    listing.on_reconcile = lambda: _exec(
        migrated_url,
        "INSERT INTO app.excluded_page (tenant_id, page_id) VALUES (:t, :p)",
        t=T,
        p=PAGE_A,
    )
    await _reconcile(worker_engine, "notion", listing)
    docs = "SELECT source_id FROM core.document WHERE tenant_id = :t"
    chunks = "SELECT source_id FROM core.document_chunk WHERE tenant_id = :t"
    raw = "SELECT source_id FROM raw.record WHERE tenant_id = :t"
    assert _col(migrated_url, docs, t=T) == [PAGE_B]
    assert _col(migrated_url, chunks, t=T) == [f"{PAGE_B}:0"]
    assert _col(migrated_url, raw, t=T) == [PAGE_B]


@pytest.mark.integration
@pytest.mark.req("REQ-075")
async def test_req075_undeclared_entity_stops_the_run_and_deletes_nothing(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _raw(migrated_url, "moco", "time_entry", "x")
    listing = Listing("moco", ("time_entry",), {"time_entry": set(), "bogus": set()})
    with pytest.raises(ValueError, match="undeclared"):
        await _reconcile(worker_engine, "moco", listing)
    raw = "SELECT source_id FROM raw.record WHERE tenant_id = :t"
    assert _col(migrated_url, raw, t=T) == ["x"]


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_purge_waits_for_an_index_job_that_holds_the_page_lock(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_pages(migrated_url)
    listing = Listing("notion", ("document",), {"document": {PAGE_B}})
    engine = create_engine(migrated_url)
    with engine.connect() as conn:  # stands for an index.update job in flight for page A
        conn.execute(
            text("SELECT pg_advisory_xact_lock(hashtext('aiad.index:' || :t || ':' || :p))"),
            {"t": T, "p": PAGE_A},
        )
        task = asyncio.create_task(_reconcile(worker_engine, "notion", listing))
        await asyncio.sleep(1.5)
        assert not task.done()
        conn.commit()
    await asyncio.wait_for(task, 10)
    engine.dispose()
    docs = "SELECT source_id FROM core.document WHERE tenant_id = :t"
    assert _col(migrated_url, docs, t=T) == [PAGE_B]


def _one(source: str, entity: str, keep: Any) -> Listing:
    return Listing(source, (entity,), {entity: set(keep)})


def _exclude(url: str, page: str) -> None:
    sql = "INSERT INTO app.excluded_page (tenant_id, page_id) VALUES (:t, :p)"
    _exec(url, sql, t=T, p=page)


def _job(payload: dict[str, Any]) -> Job:
    return Job(uuid.uuid4(), T, "high", "sync.reconcile", payload, 1, 5, "w")


def _ids(prefix: str, n: int) -> list[str]:
    return [f"{prefix}{i:02d}" for i in range(n)]


def _hex(n: int) -> str:
    return f"{n:032x}"


def _runs_of(url: str, source: str) -> list[str]:
    sql = (
        "SELECT status || ':' || coalesce(error, '') FROM app.sync_run"
        " WHERE job_type = 'reconcile' AND tenant_id = :t AND source = :s ORDER BY started_at, id"
    )
    return _col(url, sql, t=T, s=source)


def _raw_ids(url: str, source: str, entity: str) -> list[str]:
    sql = "SELECT source_id FROM raw.record WHERE tenant_id = :t AND source = :s AND entity = :e"
    return sorted(_col(url, sql + " ORDER BY 1", t=T, s=source, e=entity))


async def _stopped(engine: AsyncEngine, source: str, listing: Listing, **kwargs: Any) -> None:
    with pytest.raises(MassDeleteStopped):
        await _reconcile(engine, source, listing, 20, **kwargs)


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-058")
async def test_req009_req058_a_30_percent_delete_stops_and_records_the_counts(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    ids = _ids("i", 30)
    _raw(migrated_url, "jira", "issue", *ids)
    listing = _one("jira", "issue", ids[9:])
    await _stopped(worker_engine, "jira", listing)
    assert len(_raw_ids(migrated_url, "jira", "issue")) == 30
    assert _runs_of(migrated_url, "jira") == ["failed:MassDeleteStopped"]
    counts = "SELECT counts -> 'issue' FROM app.sync_run WHERE tenant_id = :t"
    assert _col(migrated_url, counts, t=T) == [{"stored": 30, "toDelete": 9, "deleted": 0}]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_a_20_percent_delete_runs(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    ids = _ids("i", 30)
    _raw(migrated_url, "jira", "issue", *ids)
    await _reconcile(worker_engine, "jira", _one("jira", "issue", ids[6:]), 20)
    assert _raw_ids(migrated_url, "jira", "issue") == ids[6:]
    assert _runs_of(migrated_url, "jira") == ["success:"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_the_threshold_is_configurable(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    ids = _ids("i", 30)
    _raw(migrated_url, "jira", "issue", *ids)
    await _reconcile(worker_engine, "jira", _one("jira", "issue", ids[9:]), 50)
    assert _raw_ids(migrated_url, "jira", "issue") == ids[9:]


def _seed_teamos(url: str) -> None:
    for entity in ("client", "project", "document"):
        _raw(url, "notion", entity, *[_hex(n) for n in range(10)])


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-010")
async def test_req009_req010_teamos_wrong_database_stops_on_projects_and_clients(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_teamos(migrated_url)
    documents = {_hex(n) for n in range(10)}
    listing = Listing(
        "notion",
        ("client", "project", "document"),
        {"client": set(), "project": set(), "document": documents},
    )
    await _stopped(worker_engine, "notion", listing)
    for entity in ("client", "project", "document"):
        assert len(_raw_ids(migrated_url, "notion", entity)) == 10
    assert _runs_of(migrated_url, "notion") == ["failed:MassDeleteStopped"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_teamos_empty_workspace_stops(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_teamos(migrated_url)
    empty: dict[str, set[str]] = {"client": set(), "project": set(), "document": set()}
    await _stopped(worker_engine, "notion", Listing("notion", tuple(empty), empty))
    assert sum(len(_raw_ids(migrated_url, "notion", e)) for e in empty) == 30
    assert _runs_of(migrated_url, "notion") == ["failed:MassDeleteStopped"]


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_excluded_page_is_purged_when_the_guard_stops_the_run(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_pages(migrated_url)
    _raw(migrated_url, "notion", "project", *[_hex(n) for n in range(10)])
    _exec(
        migrated_url,
        "INSERT INTO app.excluded_page (tenant_id, page_id) VALUES (:t, :p)",
        t=T,
        p=PAGE_A,
    )
    # The listing has page B only and no project: the projects trip the guard.
    listing = Listing("notion", ("project", "document"), {"project": set(), "document": {PAGE_B}})
    await _stopped(worker_engine, "notion", listing)
    docs = "SELECT source_id FROM core.document WHERE tenant_id = :t"
    chunks = "SELECT source_id FROM core.document_chunk WHERE tenant_id = :t"
    assert _col(migrated_url, docs, t=T) == [PAGE_B]
    assert _col(migrated_url, chunks, t=T) == [f"{PAGE_B}:0"]
    assert _raw_ids(migrated_url, "notion", "document") == [PAGE_B]
    assert len(_raw_ids(migrated_url, "notion", "project")) == 10
    counts = "SELECT counts -> 'document' ->> 'deleted' FROM app.sync_run WHERE tenant_id = :t"
    assert _col(migrated_url, counts, t=T) == ["1"]


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_excluded_pages_do_not_count_toward_the_share(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    pages = [_hex(n) for n in range(10)]
    _raw(migrated_url, "notion", "document", *pages)
    for page in pages[:4]:  # 40 percent of the pages
        _exec(
            migrated_url,
            "INSERT INTO app.excluded_page (tenant_id, page_id) VALUES (:t, :p)",
            t=T,
            p=page,
        )
    listing = Listing("notion", ("document",), {"document": set(pages[4:])})
    await _reconcile(worker_engine, "notion", listing, 20)
    assert _raw_ids(migrated_url, "notion", "document") == pages[4:]
    assert _runs_of(migrated_url, "notion") == ["success:"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_a_confirmed_run_deletes_up_to_the_recorded_count(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    ids = _ids("i", 30)
    _raw(migrated_url, "jira", "issue", *ids)
    await _stopped(worker_engine, "jira", _one("jira", "issue", ids[9:]))
    (run_id,) = _col(migrated_url, "SELECT id FROM app.sync_run WHERE tenant_id = :t", t=T)
    # A larger delete than the Admin saw stops again.
    larger = Listing("jira", ("issue",), {"issue": set(ids[10:])})
    await _stopped(worker_engine, "jira", larger, confirmed_run_id=run_id)
    assert len(_raw_ids(migrated_url, "jira", "issue")) == 30
    # The same 9 rows are deleted.
    same = _one("jira", "issue", ids[9:])
    await _reconcile(worker_engine, "jira", same, 20, confirmed_run_id=run_id)
    assert _raw_ids(migrated_url, "jira", "issue") == ids[9:]
    assert _runs_of(migrated_url, "jira")[-1] == "success:"


@pytest.mark.integration
@pytest.mark.req("REQ-057")
async def test_req057_an_excluded_page_does_not_hide_that_all_rows_go(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    projects = [_hex(n) for n in range(3)]
    _raw(migrated_url, "notion", "project", *projects, PAGE_A)
    _exclude(migrated_url, PAGE_A)
    await _stopped(worker_engine, "notion", _one("notion", "project", []))
    assert _raw_ids(migrated_url, "notion", "project") == sorted(projects)


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_a_confirmation_expires_after_a_later_successful_reconcile(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    ids = _ids("i", 30)
    _raw(migrated_url, "jira", "issue", *ids)
    await _stopped(worker_engine, "jira", _one("jira", "issue", ids[9:]))
    (run_id,) = _col(migrated_url, "SELECT id FROM app.sync_run WHERE tenant_id = :t", t=T)
    await _reconcile(worker_engine, "jira", _one("jira", "issue", ids), 20)
    await _stopped(worker_engine, "jira", _one("jira", "issue", ids[9:]), confirmed_run_id=run_id)
    assert len(_raw_ids(migrated_url, "jira", "issue")) == 30


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_an_unknown_or_foreign_confirmation_confirms_nothing(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    ids = _ids("i", 30)
    _raw(migrated_url, "jira", "issue", *ids)
    _raw(migrated_url, "linear", "issue", *ids)
    await _stopped(worker_engine, "jira", _one("jira", "issue", ids[9:]))
    (run_id,) = _col(migrated_url, "SELECT id FROM app.sync_run WHERE source = 'jira'")
    listing = Listing("linear", ("issue",), {"issue": set(ids[9:])})
    await _stopped(worker_engine, "linear", listing, confirmed_run_id=run_id)
    await _stopped(worker_engine, "linear", listing, confirmed_run_id=uuid.uuid4())
    assert len(_raw_ids(migrated_url, "linear", "issue")) == 30


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_small_deletes_are_ignored_unless_all_rows_go(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    six = _ids("a", 6)
    three = _ids("b", 3)
    _raw(migrated_url, "moco", "absence", *six)
    await _reconcile(worker_engine, "moco", _one("moco", "absence", six[2:]), 20)
    assert _raw_ids(migrated_url, "moco", "absence") == six[2:]
    _raw(migrated_url, "hubspot", "deal", *three)
    await _stopped(worker_engine, "hubspot", Listing("hubspot", ("deal",), {"deal": set()}))
    assert _raw_ids(migrated_url, "hubspot", "deal") == three


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_a_deselected_project_stops_until_it_is_confirmed(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    ids = _ids("i", 10)
    _raw(migrated_url, "jira", "issue", *ids)
    listing = Listing("jira", ("issue",), {"issue": set(ids[5:])})
    await _stopped(worker_engine, "jira", listing)
    assert len(_raw_ids(migrated_url, "jira", "issue")) == 10
    (run_id,) = _col(migrated_url, "SELECT id FROM app.sync_run WHERE tenant_id = :t", t=T)
    await _reconcile(worker_engine, "jira", listing, 20, confirmed_run_id=run_id)
    assert _raw_ids(migrated_url, "jira", "issue") == ids[5:]


@pytest.mark.integration
@pytest.mark.req("REQ-058")
async def test_req058_the_handler_ends_the_job_and_logs_the_run_id(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    ids = _ids("i", 30)
    _raw(migrated_url, "jira", "issue", *ids)
    listing = _one("jira", "issue", ids[9:])
    handler = make_reconcile_handler(worker_engine, opened(listing), 20)
    job = _job({"source": "jira"})
    with structlog.testing.capture_logs() as logs:
        await handler(AsyncMock(), job)
    (entry,) = [e for e in logs if e["event"] == "reconcile_stopped"]
    (run_id,) = _col(migrated_url, "SELECT id FROM app.sync_run WHERE tenant_id = :t", t=T)
    assert entry["run_id"] == str(run_id)
    assert entry["entities"]["issue"] == {"stored": 30, "toDelete": 9, "deleted": 0}


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_the_handler_passes_the_confirmed_run_id(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    ids = _ids("i", 30)
    _raw(migrated_url, "jira", "issue", *ids)
    listing = _one("jira", "issue", ids[9:])
    handler = make_reconcile_handler(worker_engine, opened(listing), 20)
    await handler(AsyncMock(), _job({"source": "jira"}))
    (run_id,) = _col(migrated_url, "SELECT id FROM app.sync_run WHERE tenant_id = :t", t=T)
    payload = {"source": "jira", "confirmedRunId": str(run_id)}
    await handler(AsyncMock(), _job(payload))
    assert _raw_ids(migrated_url, "jira", "issue") == ids[9:]


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.req("REQ-057")
async def test_req095_req057_a_paused_teamos_reconcile_purges_excluded_pages_without_a_request(
    worker_engine: AsyncEngine,  # noqa: F811
    migrated_url: str,  # noqa: F811
) -> None:
    excluded, kept = _hex(1), _hex(2)
    for page in (excluded, kept):
        for entity in ("client", "project", "document"):
            _raw(migrated_url, "notion", entity, page)
        _exec(
            migrated_url,
            "INSERT INTO core.document_chunk (tenant_id, source, source_id, chunk_index, content)"
            " VALUES (:t, 'notion', :i, 0, 'x')",
            t=T,
            i=f"{page}:0",
        )
    _exclude(migrated_url, excluded)
    _exec(
        migrated_url,
        "INSERT INTO app.connector (tenant_id, source, config)"
        " VALUES (:t, 'notion', '{\"paused\": true}')",
        t=T,
    )
    opened_for: list[str] = []

    @asynccontextmanager
    async def open_connector(_tenant: str, name: str) -> AsyncIterator[Any]:
        opened_for.append(name)
        raise AssertionError("a paused source must not open its connector")
        yield  # pragma: no cover

    handler = make_reconcile_handler(worker_engine, open_connector, 20)
    try:
        with structlog.testing.capture_logs() as logs:
            await handler(AsyncMock(), _job({"source": "notion"}))
    finally:
        _exec(
            migrated_url,
            "DELETE FROM app.connector WHERE tenant_id = :t AND source = 'notion'",
            t=T,
        )
    assert opened_for == []
    assert _raw_ids(migrated_url, "notion", "document") == [kept]
    chunks = "SELECT source_id FROM core.document_chunk WHERE tenant_id = :t"
    assert _col(migrated_url, chunks, t=T) == [f"{kept}:0"]
    assert _runs_of(migrated_url, "notion") == []
    [line] = [e for e in logs if e["event"] == "teamos_excluded_purged"]
    assert line["tenant_id"] == T
    assert line["counts"]["document"] == {"raw": 1, "core": 0}
    assert excluded not in str(logs)


def _seed_project(url: str, key: str, count: int) -> list[str]:
    """One synthetic Jira project with `count` issues, one sprint and one status change each."""
    ids = _ids(key.lower(), count)
    _exec(
        url,
        "INSERT INTO core.project (tenant_id, source, source_id, name) VALUES (:t, 'jira', :k, :k);"
        "INSERT INTO core.sprint (tenant_id, source, source_id, name, project_id)"
        " SELECT :t, 'jira', 's-' || :k, :k, id FROM core.project WHERE source_id = :k"
        " AND tenant_id = :t",
        t=T,
        k=key,
    )
    for i in ids:
        _exec(
            url,
            "INSERT INTO core.issue (tenant_id, source, source_id, issue_key, status, created_at,"
            " project_id) SELECT :t, 'jira', :i, :i, 'Open', now(), id FROM core.project"
            " WHERE source_id = :k AND tenant_id = :t;"
            "INSERT INTO core.issue_status_change (tenant_id, source, source_id, issue_id,"
            " to_status, changed_at) SELECT :t, 'jira', 'c-' || :i, id, 'Done', now()"
            " FROM core.issue WHERE source_id = :i AND tenant_id = :t",
            t=T,
            i=i,
            k=key,
        )
    _raw(url, "jira", "issue", *ids)
    _raw(url, "jira", "sprint", f"s-{key}")
    _raw(url, "jira", "issue_status_change", *(f"c-{i}" for i in ids))
    return ids


def _jira_listing(keep_issues: list[str], keep_sprints: set[str]) -> Listing:
    return Listing(
        "jira",
        ("issue", "sprint", "issue_status_change"),
        {
            "issue": set(keep_issues),
            "sprint": keep_sprints,
            "issue_status_change": {f"c-{i}" for i in keep_issues},
        },
    )


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-010")
async def test_req009_req010_a_confirmed_deselect_deletes_its_issues_without_a_stop(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    gone = _seed_project(migrated_url, "AAA", 8)  # 40% of the issues
    kept = _seed_project(migrated_url, "BBB", 12)
    await _reconcile(
        worker_engine,
        "jira",
        _jira_listing(kept, {"s-BBB"}),
        20,
        deselected_projects=frozenset({"AAA"}),
    )
    assert _raw_ids(migrated_url, "jira", "issue") == sorted(kept)
    assert _raw_ids(migrated_url, "jira", "sprint") == ["s-BBB"]
    issues = "SELECT count(*) FROM core.issue WHERE tenant_id = :t AND source_id = ANY(:g)"
    assert _col(migrated_url, issues, t=T, g=gone) == [0]
    assert _runs_of(migrated_url, "jira") == ["success:"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_the_same_deselect_without_confirmation_stops_the_guard(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_project(migrated_url, "AAA", 8)
    kept = _seed_project(migrated_url, "BBB", 12)
    await _stopped(worker_engine, "jira", _jira_listing(kept, {"s-BBB"}))
    assert len(_raw_ids(migrated_url, "jira", "issue")) == 20


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_a_confirmed_deselect_does_not_hide_a_loss_in_a_selected_project(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_project(migrated_url, "AAA", 8)
    selected = _seed_project(migrated_url, "BBB", 20)
    listing = _jira_listing(selected[6:], {"s-BBB"})  # 30% of BBB is missing
    await _stopped(worker_engine, "jira", listing, deselected_projects=frozenset({"AAA"}))
    assert len(_raw_ids(migrated_url, "jira", "issue")) == 28


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_a_project_selected_again_before_the_job_runs_counts_in_the_guard(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_project(migrated_url, "AAA", 8)
    kept = _seed_project(migrated_url, "BBB", 12)
    _exec(
        migrated_url,
        "INSERT INTO app.connector (tenant_id, source, config)"
        ' VALUES (:t, \'jira\', \'{"projects": ["AAA", "BBB"]}\')',
        t=T,
    )
    # The job still carries AAA as deselected, but the Admin selected it again.
    await _stopped(
        worker_engine,
        "jira",
        _jira_listing(kept, {"s-BBB"}),
        deselected_projects=frozenset({"AAA"}),
    )
    assert len(_raw_ids(migrated_url, "jira", "issue")) == 20
    _exec(migrated_url, "DELETE FROM app.connector WHERE tenant_id = :t AND source = 'jira'", t=T)


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_the_handler_reads_the_deselected_projects_of_the_job_payload(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_project(migrated_url, "AAA", 8)
    kept = _seed_project(migrated_url, "BBB", 12)
    handler = make_reconcile_handler(worker_engine, opened(_jira_listing(kept, {"s-BBB"})), 20)
    await handler(AsyncMock(), _job({"source": "jira", "deselectedProjects": ["AAA"]}))
    assert _runs_of(migrated_url, "jira") == ["success:"]
    # A malformed list confirms nothing.
    _seed_project(migrated_url, "CCC", 8)
    await handler(AsyncMock(), _job({"source": "jira", "deselectedProjects": "CCC"}))
    assert _runs_of(migrated_url, "jira")[-1] == "failed:MassDeleteStopped"


def _asana_task(
    url: str, gid: str, *projects: str, sections: tuple[str, ...] | None = None
) -> None:
    sql = (
        "INSERT INTO raw.record (tenant_id, source, entity, source_id, payload, payload_hash,"
        " synced_at) VALUES (:t, 'asana', 'task', :i, CAST(:p AS jsonb), 'h',"
        " now() - interval '1 hour')"
    )
    payload: dict[str, Any] = {"project_gids": list(projects)}
    if sections is not None:
        payload["section_names"] = list(sections)
    _exec(url, sql, t=T, i=gid, p=json.dumps(payload))
    # The same task in core, as the mapper leaves it: a work item and a link for each project.
    _exec(
        url,
        "INSERT INTO core.work_item (tenant_id, source, source_id) VALUES (:t, 'asana', :i)",
        t=T,
        i=gid,
    )
    link = (
        "INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)"
        " SELECT w.tenant_id, w.id, p.id FROM core.work_item w JOIN core.project p"
        " ON p.tenant_id = w.tenant_id AND p.source = 'asana' AND p.source_id = :g"
        " WHERE w.tenant_id = :t AND w.source = 'asana' AND w.source_id = :i"
    )
    for project in projects:
        _exec(url, link, t=T, i=gid, g=project)


def _asana_stored(url: str, gid: str) -> tuple[dict[str, Any], str]:
    """The stored payload and hash of one Asana task."""
    where = "tenant_id = :t AND source = 'asana' AND entity = 'task' AND source_id = :i"
    (payload,) = _col(url, f"SELECT payload FROM raw.record WHERE {where}", t=T, i=gid)  # noqa: S608
    (stored,) = _col(url, f"SELECT payload_hash FROM raw.record WHERE {where}", t=T, i=gid)  # noqa: S608
    return payload, stored


def _seed_asana_project(url: str, gid: str, *tasks: str) -> None:
    """A synthetic Asana project in raw and core, with raw tasks that list only this project."""
    sql = (
        "INSERT INTO core.project (tenant_id, source, source_id, name) VALUES (:t, 'asana', :g, :g)"
    )
    _exec(url, sql, t=T, g=gid)
    _raw(url, "asana", "project", gid)
    for task in tasks:
        _asana_task(url, task, gid)


def _asana_listing(projects: set[str], tasks: set[str]) -> Listing:
    return Listing("asana", ("project", "task"), {"project": projects, "task": tasks})


def _core_asana(url: str) -> list[str]:
    sql = "SELECT source_id FROM core.project WHERE tenant_id = :t AND source = 'asana' ORDER BY 1"
    return _col(url, sql, t=T)


def _core_asana_tasks(url: str) -> list[str]:
    """Each Asana work item in core with the projects of its links, as `task:project,project`."""
    sql = (
        "SELECT w.source_id || ':' || COALESCE(string_agg(p.source_id, ',' ORDER BY p.source_id),"
        " '') FROM core.work_item w LEFT JOIN core.work_item_project l ON l.work_item_id = w.id"
        " LEFT JOIN core.project p ON p.id = l.project_id WHERE w.tenant_id = :t"
        " GROUP BY w.source_id ORDER BY 1"
    )
    return _col(url, sql, t=T)


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_asana_a_task_that_left_every_selected_project_or_was_deleted_is_removed(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_asana_project(migrated_url, "1001", "t1", "t2", "t3")
    # t2 left the selection, t3 was deleted in Asana: neither is in the listing any more.
    await _reconcile(worker_engine, "asana", _asana_listing({"1001"}, {"t1"}))
    assert _raw_ids(migrated_url, "asana", "task") == ["t1"]
    assert _raw_ids(migrated_url, "asana", "project") == ["1001"]
    assert _core_asana(migrated_url) == ["1001"]
    assert _core_asana_tasks(migrated_url) == ["t1:1001"]
    assert _runs_of(migrated_url, "asana") == ["success:"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-017")
async def test_req009_asana_a_deselected_project_leaves_raw_and_core_with_its_own_tasks(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_asana_project(migrated_url, "1001", "t1")
    _seed_asana_project(migrated_url, "1002", "t2")
    _asana_task(migrated_url, "t3", "1001", "1002")  # in both: the selected project keeps it
    registry = "00000000-0000-0000-0000-0000000000aa"
    _exec(
        migrated_url,
        "INSERT INTO core.source_ref (tenant_id, entity_type, entity_id, source, source_id)"
        " VALUES (:t, 'project', :r, 'asana', '1002');"
        "INSERT INTO core.link_suggestion (tenant_id, entity_type, entity_id, source, source_id,"
        " confidence, reason) VALUES (:t, 'project', :r, 'asana', '1002', 0.9, 'Synthetic')",
        t=T,
        r=registry,
    )
    await _reconcile(worker_engine, "asana", _asana_listing({"1001"}, {"t1", "t3"}))
    assert _raw_ids(migrated_url, "asana", "project") == ["1001"]
    assert _core_asana(migrated_url) == ["1001"]
    assert _raw_ids(migrated_url, "asana", "task") == ["t1", "t3"]
    # The task of both projects stays and loses the link to the project that left.
    assert _core_asana_tasks(migrated_url) == ["t1:1001", "t3:1001"]
    for table in ("source_ref", "link_suggestion"):
        sql = f"SELECT count(*) FROM core.{table} WHERE tenant_id = :t"  # noqa: S608
        assert _col(migrated_url, sql, t=T) == [0]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-058")
async def test_req009_asana_the_guard_stops_a_large_loss_and_records_the_counts(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    ids = _ids("t", 30)
    _seed_asana_project(migrated_url, "1001", *ids)
    await _stopped(worker_engine, "asana", _asana_listing({"1001"}, set(ids[9:])))
    assert len(_raw_ids(migrated_url, "asana", "task")) == 30
    assert _core_asana(migrated_url) == ["1001"]
    assert len(_core_asana_tasks(migrated_url)) == 30
    assert _runs_of(migrated_url, "asana") == ["failed:MassDeleteStopped"]
    counts = "SELECT counts FROM app.sync_run WHERE tenant_id = :t AND source = 'asana'"
    (found,) = _col(migrated_url, counts, t=T)
    assert found["task"] == {"stored": 30, "toDelete": 9, "deleted": 0}
    assert found["project"] == {"stored": 1, "toDelete": 0, "deleted": 0}


def _seed_deselect(url: str) -> list[str]:
    _seed_asana_project(url, "1001", *_ids("d", 10))  # deselected, 10 tasks only in it
    kept = _ids("k", 12)
    _seed_asana_project(url, "1002", *kept)
    _asana_task(url, "both", "1001", "1002")
    return [*kept, "both"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_asana_a_confirmed_deselect_skips_the_guard_for_its_rows_only_with_the_payload(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    kept = _seed_deselect(migrated_url)
    listing = _asana_listing({"1002"}, set(kept))
    handler = make_reconcile_handler(worker_engine, opened(listing), 20)
    await handler(AsyncMock(), _job({"source": "asana"}))
    assert _runs_of(migrated_url, "asana") == ["failed:MassDeleteStopped"]
    assert len(_raw_ids(migrated_url, "asana", "task")) == 23
    await handler(AsyncMock(), _job({"source": "asana", "deselectedProjects": ["1001"]}))
    assert _runs_of(migrated_url, "asana")[-1] == "success:"
    assert _raw_ids(migrated_url, "asana", "task") == sorted(kept)
    assert _raw_ids(migrated_url, "asana", "project") == ["1002"]
    assert _core_asana(migrated_url) == ["1002"]
    assert _core_asana_tasks(migrated_url) == [f"{task}:1002" for task in sorted(kept)]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_asana_a_confirmed_deselect_does_not_hide_a_loss_in_a_selected_project(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    kept = _seed_deselect(migrated_url)
    # Besides the deselected project, 8 of the 13 tasks of the selected one are gone.
    listing = _asana_listing({"1002"}, set(kept[8:]))
    await _stopped(worker_engine, "asana", listing, deselected_projects=frozenset({"1001"}))
    assert len(_raw_ids(migrated_url, "asana", "task")) == 23


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-098")
async def test_req009_asana_a_project_that_is_gone_goes_with_its_tasks_and_the_others_stay(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    from connectors.asana.test_asana_reconcile import GoneAsana
    from connectors.asana.test_asana_sync import BASE, P1, P2

    fake = GoneAsana({P1: 3, P2: 3})
    fake.gone = {P2: 404}
    _seed_asana_project(migrated_url, P1, *(f"{P1}{n:04d}" for n in range(3)))
    _seed_asana_project(migrated_url, P2, *(f"{P2}{n:04d}" for n in range(3)))
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        await run_reconcile(
            worker_engine, T, "asana", opened(fake.connector([P1, P2])), max_delete_percent=100
        )
    assert _raw_ids(migrated_url, "asana", "project") == [P1]
    assert _core_asana(migrated_url) == [P1]
    assert _raw_ids(migrated_url, "asana", "task") == [f"{P1}{n:04d}" for n in range(3)]


@pytest.mark.integration
@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-077")
async def test_req098_asana_a_task_that_stays_loses_the_id_and_section_of_a_deselected_project(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_asana_project(migrated_url, "1001", "t1")
    _seed_asana_project(migrated_url, "1002", "t2")
    _asana_task(migrated_url, "t3", "1002", "1001", sections=("Synthetic gone", "Synthetic kept"))
    with structlog.testing.capture_logs() as logs:
        await _reconcile(worker_engine, "asana", _asana_listing({"1001"}, {"t1", "t3"}))
    assert _raw_ids(migrated_url, "asana", "task") == ["t1", "t3"]
    payload, stored = _asana_stored(migrated_url, "t3")
    assert payload == {"project_gids": ["1001"], "section_names": ["Synthetic kept"]}
    # The hash follows the payload, so the next sync of the same task writes nothing.
    assert stored == payload_hash(payload)
    # A task that lists kept projects only is not touched.
    assert _asana_stored(migrated_url, "t1") == ({"project_gids": ["1001"]}, "h")
    trimmed = [entry for entry in logs if entry["event"] == "asana_tasks_trimmed"]
    assert trimmed == [{"event": "asana_tasks_trimmed", "log_level": "info", "count": 1}]


@pytest.mark.integration
@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-009")
async def test_req098_asana_a_stopped_run_changes_no_task_and_the_confirmed_run_does(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    kept = _seed_deselect(migrated_url)
    handler = make_reconcile_handler(worker_engine, opened(_asana_listing({"1002"}, set(kept))), 20)
    await handler(AsyncMock(), _job({"source": "asana"}))
    assert _runs_of(migrated_url, "asana") == ["failed:MassDeleteStopped"]
    assert _asana_stored(migrated_url, "both") == ({"project_gids": ["1001", "1002"]}, "h")
    await handler(AsyncMock(), _job({"source": "asana", "deselectedProjects": ["1001"]}))
    assert _runs_of(migrated_url, "asana")[-1] == "success:"
    payload, stored = _asana_stored(migrated_url, "both")
    assert payload == {"project_gids": ["1002"]}
    assert stored == payload_hash(payload)


@pytest.mark.integration
@pytest.mark.req("REQ-098")
async def test_req098_asana_a_task_synced_during_the_listing_keeps_its_projects(
    worker_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_asana_project(migrated_url, "1001", "t1")
    listing = _asana_listing({"1001"}, {"t1", "fresh"})
    # A sync wrote this task while the listing ran, with a project that was selected just then.
    listing.on_reconcile = lambda: _exec(
        migrated_url,
        "INSERT INTO raw.record (tenant_id, source, entity, source_id, payload, payload_hash)"
        " VALUES (:t, 'asana', 'task', 'fresh', CAST(:p AS jsonb), 'h')",
        t=T,
        p=json.dumps({"project_gids": ["1001", "1003"]}),
    )
    await _reconcile(worker_engine, "asana", listing)
    assert _asana_stored(migrated_url, "fresh") == ({"project_gids": ["1001", "1003"]}, "h")
