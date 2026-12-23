"""Nightly reconciliation (AIAD-154, REQ-009, REQ-010, REQ-057, REQ-075).

`sync.reconcile` asks the connector for the source IDs that still exist, then deletes the stored
records that are missing: from `raw`, `core`, the document chunks (the knowledge index) and, by
rebuild in the same transaction, the curated aggregates. A deselected Jira project or an excluded
TeamOS page is simply missing from the listing, so the same diff removes it.

Rules that keep the delete safe:
- An entity key that the connector does not return is not reconciled (a MOCO area that is off
  keeps its stored records, OQ-47b). An empty set for a returned key means "all deleted".
- The connector call comes first. If it fails, nothing is deleted.
- Only rows synced before the listing started are deleted, so a record that an incremental
  sync wrote while the listing ran is not removed.
- The excluded-pages list is read at purge time, in the purge transaction, so a page added while
  a reconcile runs is still purged (AIAD-135).
- Mass-delete guard (AIAD-351): if the listing would delete more than `max_delete_percent` of the
  stored rows of any entity, nothing is deleted except the excluded pages (REQ-057). The run ends
  `failed` with `error = MassDeleteStopped` and the counts. An entity with fewer than
  MIN_DELETE_ROWS rows to delete is ignored, unless all its rows would go. A job that carries the
  ID of a stopped run deletes up to the `toDelete` count of that run, not more.
- A job that carries `deselectedProjects` (AIAD-383: an Admin confirmed the removal of these Jira
  projects) does not count the issues, sprints and status changes of those projects. Every other
  row stays guarded. For Asana (AIAD-498) it does not count the deselected projects and the tasks
  that are in no other project. An Asana task goes from `raw` and from `core.work_item`, with
  its project links (AIAD-532).
- An Asana task that stays lists only the projects that stay (AIAD-514). A task in two projects
  is one record: when one project leaves the listing, the record loses the ID and the section
  name of that project. This is a change of the payload, not a delete, so the guard does not
  count it. It does not run when the guard stops the run.
"""

import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.admin.excluded_pages import SOURCE as TEAMOS_SOURCE
from aiad.admin.excluded_pages import normalize_page_id
from aiad.metrics.refresh import refresh_hours, refresh_issues
from aiad.sync.backfill import OpenConnector
from aiad.sync.connector_config import source_paused
from aiad.sync.queue import Job
from aiad.sync.raw_writer import WriteCounts, payload_hash
from aiad.sync.runs import record_run
from aiad.sync.worker import Handler
from aiad.tenancy.worker import run_job

log = structlog.get_logger()

# (source, entity) -> the core table that holds the record under (source, source_id).
CORE_TABLES: Mapping[tuple[str, str], str] = {
    ("moco", "customer"): "core.client",
    ("moco", "project"): "core.project",
    ("moco", "task"): "core.task",
    ("moco", "budget"): "core.budget",
    ("moco", "employment"): "core.employment_contract",
    ("moco", "absence"): "core.absence",
    ("moco", "time_entry"): "core.time_entry",
    ("moco", "invoice"): "core.invoice",
    ("moco", "planned_billing"): "core.planned_billing",
    ("notion", "client"): "core.client",
    ("notion", "project"): "core.project",
    ("notion", "document"): "core.document",
    ("jira", "issue"): "core.issue",
    ("jira", "sprint"): "core.sprint",
    ("jira", "issue_status_change"): "core.issue_status_change",
    ("asana", "project"): "core.project",
    ("asana", "task"): "core.work_item",
    ("hubspot", "company"): "core.company",
    ("hubspot", "deal"): "core.deal",
}
# The guard ignores an entity with fewer rows to delete, unless all of its rows would go.
MIN_DELETE_ROWS = 5
# Entities whose text is indexed as chunks `<source_id>:<n>` in core.document_chunk.
CHUNKED = frozenset({("notion", "document"), ("jira", "issue")})
# TeamOS stores a page as a client, a project and a document row under the same page ID.
PAGE_ENTITIES = ("client", "project", "document")
# A MOCO user or a HubSpot owner becomes a person with an identity; the person goes when no
# identity is left.
PERSON_ENTITIES = frozenset({("moco", "user"), ("hubspot", "owner")})

_NOW = text("SELECT now()")
_EXCLUDED = text("SELECT page_id FROM app.excluded_page")
_STORED = text(
    "SELECT source_id, synced_at < :started AS settled FROM raw.record"
    " WHERE tenant_id = current_setting('app.tenant_id') AND source = :s AND entity = :e"
)
_CONFIRMED = text(
    "SELECT r.counts -> :e ->> 'toDelete' FROM app.sync_run r WHERE r.id = :id"
    " AND r.tenant_id = current_setting('app.tenant_id') AND r.source = :s"
    " AND r.job_type = 'reconcile' AND r.error = 'MassDeleteStopped'"
    # A later successful reconcile replaced what the Admin saw: the confirmation has expired.
    " AND NOT EXISTS (SELECT 1 FROM app.sync_run n WHERE n.tenant_id = r.tenant_id"
    " AND n.source = r.source AND n.job_type = 'reconcile' AND n.status = 'success'"
    " AND n.started_at > r.started_at)"
)
_CONFIG = text("SELECT config FROM app.connector WHERE source = :s")
# Rows of the deselected Jira projects, by source ID. A status change belongs to its issue.
# Limit: a sprint counts under its main project only, so a shared sprint whose main project is
# deselected is left out of the guard count.
_OF_PROJECTS = {
    "issue": text(
        "SELECT i.source_id FROM core.issue i JOIN core.project p ON p.id = i.project_id"
        " WHERE i.tenant_id = current_setting('app.tenant_id') AND i.source = 'jira'"
        " AND p.source = 'jira' AND p.source_id = ANY(CAST(:keys AS text[]))"
    ),
    "sprint": text(
        "SELECT s.source_id FROM core.sprint s JOIN core.project p ON p.id = s.project_id"
        " WHERE s.tenant_id = current_setting('app.tenant_id') AND s.source = 'jira'"
        " AND p.source = 'jira' AND p.source_id = ANY(CAST(:keys AS text[]))"
    ),
    "issue_status_change": text(
        "SELECT c.source_id FROM core.issue_status_change c JOIN core.issue i ON i.id = c.issue_id"
        " JOIN core.project p ON p.id = i.project_id"
        " WHERE c.tenant_id = current_setting('app.tenant_id') AND c.source = 'jira'"
        " AND p.source = 'jira' AND p.source_id = ANY(CAST(:keys AS text[]))"
    ),
}
# Asana: a stored task belongs to the deselected projects when each ID in its list is deselected.
_OF_ASANA_PROJECTS = {
    "project": text(
        "SELECT source_id FROM raw.record WHERE tenant_id = current_setting('app.tenant_id')"
        " AND source = 'asana' AND entity = 'project'"
        " AND source_id = ANY(CAST(:keys AS text[]))"
    ),
    "task": text(
        "SELECT source_id FROM raw.record WHERE tenant_id = current_setting('app.tenant_id')"
        " AND source = 'asana' AND entity = 'task' AND (payload -> 'project_gids') <> '[]'::jsonb"
        " AND (payload -> 'project_gids') <@ to_jsonb(CAST(:keys AS text[]))"
    ),
}
_DESELECTABLE = {"jira": _OF_PROJECTS, "asana": _OF_ASANA_PROJECTS}
ASANA_SOURCE = "asana"
# Asana: the settled tasks that list a project outside the kept ones (AIAD-514).
_ASANA_TASKS_OUTSIDE = text(
    "SELECT source_id, payload FROM raw.record WHERE tenant_id = current_setting('app.tenant_id')"
    " AND source = 'asana' AND entity = 'task' AND synced_at < :started"
    " AND jsonb_typeof(payload -> 'project_gids') = 'array'"
    " AND NOT (payload -> 'project_gids') <@ to_jsonb(CAST(:kept AS text[])) FOR UPDATE"
)
_SET_ASANA_TASK = text(
    "UPDATE raw.record SET payload = CAST(:payload AS jsonb), payload_hash = :hash"
    " WHERE tenant_id = current_setting('app.tenant_id') AND source = 'asana'"
    " AND entity = 'task' AND source_id = :id"
)
_DELETE_RAW = text(
    "DELETE FROM raw.record WHERE tenant_id = current_setting('app.tenant_id')"
    " AND source = :s AND entity = :e AND source_id = ANY(CAST(:ids AS text[]))"
)
_DELETE_CHUNKS = text(
    "DELETE FROM core.document_chunk WHERE tenant_id = current_setting('app.tenant_id')"
    " AND source = :s AND (source_id = ANY(CAST(:ids AS text[]))"
    " OR split_part(source_id, ':', 1) = ANY(CAST(:ids AS text[])))"
)
# The same lock as index_page: an index job in flight for the page finishes first.
_PAGE_LOCK = text(
    "SELECT pg_advisory_xact_lock(hashtext('aiad.index:' || current_setting('app.tenant_id')"
    " || ':' || :page_id))"
)
_PERSONS = text(
    "DELETE FROM core.person_identity WHERE tenant_id = current_setting('app.tenant_id')"
    " AND source = :s AND external_id = ANY(CAST(:ids AS text[])) RETURNING person_id"
)
_ORPHANS = text(
    "SELECT p.id FROM core.person p WHERE p.id = ANY(CAST(:ids AS uuid[]))"
    " AND NOT EXISTS (SELECT 1 FROM core.person_identity i"
    " WHERE i.tenant_id = p.tenant_id AND i.person_id = p.id)"
)
# Foreign keys that point at a table: (table, column, NOT NULL, has an id column). The last
# column of a (tenant_id, column) key is the reference.
_REFERRERS = text(
    "SELECT format('%I.%I', n.nspname, r.relname) AS tbl, a.attname AS col,"
    " a.attnotnull AS required, EXISTS (SELECT 1 FROM pg_attribute i WHERE i.attrelid = c.conrelid"
    " AND i.attname = 'id' AND NOT i.attisdropped) AS has_id"
    " FROM pg_constraint c JOIN pg_class r ON r.oid = c.conrelid"
    " JOIN pg_namespace n ON n.oid = r.relnamespace"
    " JOIN pg_attribute a ON a.attrelid = c.conrelid"
    " AND a.attnum = c.conkey[array_length(c.conkey, 1)]"
    " WHERE c.contype = 'f' AND c.confrelid = CAST(:tbl AS regclass)"
)
_UNLINK = (
    text("DELETE FROM core.source_ref WHERE entity_id = ANY(CAST(:ids AS uuid[]))"),
    text("DELETE FROM core.link_suggestion WHERE entity_id = ANY(CAST(:ids AS uuid[]))"),
)
# Link suggestions (AIAD-157) hold the source record as (source, source_id), not as entity_id.
_LINKED_ENTITY = {"core.client": "client", "core.company": "client", "core.project": "project"}
_UNLINK_SOURCE = tuple(
    text(
        f"DELETE FROM core.{table} WHERE entity_type = :entity_type AND (source, source_id) IN"  # noqa: S608
        " (SELECT * FROM unnest(CAST(:sources AS text[]), CAST(:source_ids AS text[])))"
    )
    for table in ("source_ref", "link_suggestion")
)


@dataclass
class Purged:
    raw: int = 0
    core: int = 0


@dataclass
class PurgeResult:
    purged: dict[str, Purged]
    # entity -> (stored rows, rows the listing would delete), for the listed entities
    shares: dict[str, tuple[int, int]]
    stopped: bool


class MassDeleteStopped(Exception):
    """The listing would delete too many rows. Carries counts only, no record content."""

    def __init__(self, run_id: uuid.UUID | None, entities: Mapping[str, Mapping[str, int]]):
        super().__init__("reconcile stopped by the mass-delete guard")
        self.run_id = run_id
        self.entities = entities


async def _core_ids(
    session: AsyncSession, table: str, source: str, ids: list[str]
) -> list[uuid.UUID]:
    query = text(
        f"SELECT id FROM {table} WHERE tenant_id = current_setting('app.tenant_id')"  # noqa: S608
        " AND source = :s AND source_id = ANY(CAST(:ids AS text[]))"
    )
    return list((await session.execute(query, {"s": source, "ids": ids})).scalars())


async def delete_core_rows(session: AsyncSession, table: str, ids: list[uuid.UUID]) -> int:
    """Delete rows by ID and what depends on them: required references delete the child row,
    optional references are set to NULL. Table and column names come from the catalog."""
    if not ids:
        return 0
    for ref in (await session.execute(_REFERRERS, {"tbl": table})).mappings():
        where = f"{ref['col']} = ANY(CAST(:ids AS uuid[]))"
        if not ref["required"]:
            sql = f"UPDATE {ref['tbl']} SET {ref['col']} = NULL WHERE {where}"  # noqa: S608
            await session.execute(text(sql), {"ids": ids})
        elif ref["has_id"]:
            sql = f"SELECT id FROM {ref['tbl']} WHERE {where}"  # noqa: S608
            children = list((await session.execute(text(sql), {"ids": ids})).scalars())
            await delete_core_rows(session, ref["tbl"], children)
        else:
            await session.execute(text(f"DELETE FROM {ref['tbl']} WHERE {where}"), {"ids": ids})  # noqa: S608
    for statement in _UNLINK:
        await session.execute(statement, {"ids": ids})
    if table in _LINKED_ENTITY:
        rows = await session.execute(
            text(f"SELECT source, source_id FROM {table} WHERE id = ANY(CAST(:ids AS uuid[]))"),  # noqa: S608
            {"ids": ids},
        )
        pairs = rows.all()
        for statement in _UNLINK_SOURCE:
            await session.execute(
                statement,
                {
                    "entity_type": _LINKED_ENTITY[table],
                    "sources": [r.source for r in pairs],
                    "source_ids": [r.source_id for r in pairs],
                },
            )
    result = await session.execute(
        text(f"DELETE FROM {table} WHERE id = ANY(CAST(:ids AS uuid[]))"),  # noqa: S608
        {"ids": ids},
    )
    return int(result.rowcount)  # type: ignore[attr-defined]


async def _delete_people(session: AsyncSession, source: str, ids: list[str]) -> int:
    persons = list((await session.execute(_PERSONS, {"s": source, "ids": ids})).scalars())
    orphans = list((await session.execute(_ORPHANS, {"ids": persons})).scalars())
    return await delete_core_rows(session, "core.person", orphans)


async def _stale(
    session: AsyncSession, source: str, entity: str, keep: frozenset[str], started: datetime
) -> tuple[set[str], set[str]]:
    rows = list(await session.execute(_STORED, {"s": source, "e": entity, "started": started}))
    stale = {row.source_id for row in rows if row.settled and row.source_id not in keep}
    return {row.source_id for row in rows}, stale


def _trips(stored: int, stale: int, max_percent: int) -> bool:
    if stored == 0 or stale == 0:
        return False
    return stale * 100 > stored * max_percent and (stale >= MIN_DELETE_ROWS or stale == stored)


async def _allowed(
    session: AsyncSession, source: str, entity: str, stale: int, run_id: uuid.UUID | None
) -> bool:
    """True when a stopped run that an Admin confirmed recorded at least this many rows."""
    if run_id is None:
        return False
    params = {"e": entity, "id": run_id, "s": source}
    recorded = (await session.execute(_CONFIRMED, params)).scalar_one_or_none()
    return recorded is not None and stale <= int(recorded)


async def _delete(
    session: AsyncSession, source: str, stale: Mapping[str, set[str]]
) -> dict[str, Purged]:
    purged: dict[str, Purged] = {}
    for entity, found in stale.items():
        if not found:
            continue
        ids = sorted(found)
        done = purged.setdefault(entity, Purged())
        if (source, entity) in CHUNKED:
            if source == TEAMOS_SOURCE:
                for page_id in ids:  # sorted: one lock order for all jobs
                    await session.execute(_PAGE_LOCK, {"page_id": page_id})
            await session.execute(_DELETE_CHUNKS, {"s": source, "ids": ids})
        table = CORE_TABLES.get((source, entity))
        if table is not None:
            done.core = await delete_core_rows(
                session, table, await _core_ids(session, table, source, ids)
            )
        elif (source, entity) in PERSON_ENTITIES:
            done.core = await _delete_people(session, source, ids)
        result = await session.execute(_DELETE_RAW, {"s": source, "e": entity, "ids": ids})
        done.raw = int(result.rowcount)  # type: ignore[attr-defined]
    if any(p.core for p in purged.values()):
        # Rebuild the curated tables here, so no stale number outlives the purge.
        await refresh_hours(session)
        await refresh_issues(session)
    return purged


def _only_kept_projects(payload: Mapping[str, Any], kept: frozenset[str]) -> dict[str, Any] | None:
    """The task payload with the kept projects only; `project_gids` and `section_names` keep
    their common order. None when nothing changes, or when no project stays: that task belongs
    to the guarded delete, not to this change."""
    gids = payload.get("project_gids")
    if not isinstance(gids, list):
        return None
    keep = [i for i, gid in enumerate(gids) if gid in kept]
    if not keep or len(keep) == len(gids):
        return None
    trimmed = {**payload, "project_gids": [gids[i] for i in keep]}
    names = payload.get("section_names")
    if isinstance(names, list):
        trimmed["section_names"] = [names[i] if i < len(names) else "" for i in keep]
    return trimmed


async def _trim_asana_tasks(session: AsyncSession, kept: frozenset[str], started: datetime) -> int:
    """Remove the projects that left the listing from the Asana tasks that stay (AIAD-514).

    A deselected project, or one that Asana deleted, is not in `kept`. Its record goes with the
    delete. A task that is also in a kept project stays, and its stored payload must not keep
    the ID and the section name of the project that left (REQ-098, REQ-077). Only rows synced
    before the listing started change, as for a delete. The hash follows the payload, so the
    next sync of the same task writes nothing. Returns the number of changed rows.
    """
    if not kept:
        return 0  # no project stays: each stored task goes through the guarded delete
    rows = await session.execute(_ASANA_TASKS_OUTSIDE, {"kept": sorted(kept), "started": started})
    changes = []
    for row in rows:
        trimmed = _only_kept_projects(row.payload, kept)
        if trimmed is not None:
            changes.append(
                {"id": row.source_id, "payload": json.dumps(trimmed), "hash": payload_hash(trimmed)}
            )
    if changes:
        await session.execute(_SET_ASANA_TASK, changes)
    return len(changes)


async def _selected_projects(session: AsyncSession, source: str) -> frozenset[str]:
    config = (await session.execute(_CONFIG, {"s": source})).scalar_one_or_none()
    return frozenset(config.get("projects", [])) if config else frozenset()


async def _purge(
    session: AsyncSession,
    source: str,
    listed: Mapping[str, frozenset[str]],
    started: datetime,
    max_delete_percent: int,
    confirmed_run_id: uuid.UUID | None,
    deselected: frozenset[str] = frozenset(),
) -> PurgeResult:
    stale: dict[str, set[str]] = {}
    shares: dict[str, tuple[int, int]] = {}
    excluded: set[str] = set()
    if source == TEAMOS_SOURCE:
        # Read now, not when the job was queued: a page added during the run is purged too.
        excluded = {normalize_page_id(p) for p in (await session.execute(_EXCLUDED)).scalars()}
    stopped = False
    for entity, keep in listed.items():
        stored_ids, found = await _stale(session, source, entity, keep, started)
        stale[entity] = found
        # An Admin excluded these pages on purpose (REQ-057): they count in neither number.
        skip = excluded if entity in PAGE_ENTITIES else set()
        of_projects = _DESELECTABLE.get(source, {}).get(entity)
        if deselected and of_projects is not None:
            # Read now: a project selected again since the job was queued counts in the guard.
            keys = sorted(deselected - await _selected_projects(session, source))
            skip = set((await session.execute(of_projects, {"keys": keys})).scalars())
        stored, counted = len(stored_ids - skip), len(found - skip)
        shares[entity] = (stored, counted)
        if _trips(stored, counted, max_delete_percent) and not await _allowed(
            session, source, entity, counted, confirmed_run_id
        ):
            stopped = True
    for entity in PAGE_ENTITIES:
        if excluded:
            stale.setdefault(entity, set()).update(excluded)
    if stopped:
        # Only the excluded pages go; the commit of this transaction keeps that purge.
        stale = {
            e: (found & excluded if e in PAGE_ENTITIES else set()) for e, found in stale.items()
        }
    purged = await _delete(session, source, stale)
    if source == ASANA_SOURCE and not stopped and "project" in listed:
        trimmed = await _trim_asana_tasks(session, listed["project"], started)
        if trimmed:
            log.info("asana_tasks_trimmed", count=trimmed)
    return PurgeResult(purged, shares, stopped)


async def purge_excluded_pages(engine: AsyncEngine, tenant_id: str) -> None:
    """Delete the stored rows and chunks of the excluded TeamOS pages, with no source request.

    A paused source skips its reconcile, but the purge of an excluded page must not wait for a
    resume (REQ-057, REQ-077): it needs local data only.
    """

    async def purge(session: AsyncSession) -> dict[str, Purged]:
        excluded = {normalize_page_id(p) for p in (await session.execute(_EXCLUDED)).scalars()}
        if not excluded:
            return {}
        return await _delete(session, TEAMOS_SOURCE, {e: excluded for e in PAGE_ENTITIES})

    purged = await run_job(engine, tenant_id, purge)
    if purged:
        # Counts only: a page ID or a page text never reaches the log (REQ-070).
        log.info(
            "teamos_excluded_purged",
            tenant_id=tenant_id,
            counts={e: {"raw": p.raw, "core": p.core} for e, p in purged.items()},
        )


async def run_reconcile(
    engine: AsyncEngine,
    tenant_id: str,
    source: str,
    open_connector: OpenConnector,
    *,
    max_delete_percent: int,
    confirmed_run_id: uuid.UUID | None = None,
    deselected_projects: frozenset[str] = frozenset(),
) -> None:
    async def clock(session: AsyncSession) -> datetime:
        now: datetime = (await session.execute(_NOW)).scalar_one()
        return now

    started = await run_job(engine, tenant_id, clock)
    # The connector opens inside the run row, so a setup failure is recorded as a failed run.
    async with (
        record_run(engine, tenant_id, source, "reconcile") as counts,
        open_connector(tenant_id, source) as connector,
    ):
        description = connector.describe()
        listed = await connector.reconcile()
        unknown = sorted(set(listed) - set(description.entities))
        if unknown:
            raise ValueError(f"reconcile listed undeclared entities: {', '.join(unknown)}")

        async def purge(session: AsyncSession) -> PurgeResult:
            return await _purge(
                session,
                source,
                listed,
                started,
                max_delete_percent,
                confirmed_run_id,
                deselected_projects,
            )

        result = await run_job(engine, tenant_id, purge)
        purged = result.purged
        if result.stopped:
            for entity in listed.keys() | purged.keys():
                stored, to_delete = result.shares.get(entity, (0, 0))
                deleted = purged.get(entity, Purged()).raw
                counts.by_entity[entity] = {
                    "stored": stored,
                    "toDelete": to_delete,
                    "deleted": deleted,
                }
            raise MassDeleteStopped(counts.run_id, counts.by_entity)
        for entity in listed.keys() | purged.keys():
            done = purged.get(entity, Purged())
            kept = len(listed.get(entity, ()))
            counts.add(WriteCounts(written=0, unchanged=kept), kept, entity)
            counts.by_entity[entity]["deleted"] = done.raw
        log.info(
            "reconcile_done",
            tenant_id=tenant_id,
            source=source,
            deleted={e: p.raw for e, p in purged.items()},
        )


def _confirmed_run_id(payload: Mapping[str, object]) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(payload["confirmedRunId"]))
    except (KeyError, ValueError):
        return None  # an unknown ID confirms nothing: the guard decides as without one


def _deselected_projects(payload: Mapping[str, object]) -> frozenset[str]:
    value = payload.get("deselectedProjects")
    if not isinstance(value, list) or not all(isinstance(k, str) for k in value):
        return frozenset()  # a malformed list confirms nothing
    return frozenset(value)


def make_reconcile_handler(
    engine: AsyncEngine, open_connector: OpenConnector, max_delete_percent: int
) -> Handler:
    """The `sync.reconcile` handler; it runs its own transactions, not the job session."""

    async def handle(_: AsyncSession, job: Job) -> None:
        source = str(job.payload["source"])
        # A job queued before a pause ends here, before any source request (REQ-095).
        if await run_job(engine, job.tenant_id, lambda s: source_paused(s, source)):
            if source == TEAMOS_SOURCE:
                await purge_excluded_pages(engine, job.tenant_id)
            return
        try:
            await run_reconcile(
                engine,
                job.tenant_id,
                source,
                open_connector,
                max_delete_percent=max_delete_percent,
                confirmed_run_id=_confirmed_run_id(job.payload),
                deselected_projects=_deselected_projects(job.payload),
            )
        except MassDeleteStopped as stopped:
            # No retry: it would only stop again and write more failed runs.
            log.warning(
                "reconcile_stopped",
                tenant_id=job.tenant_id,
                source=source,
                run_id=str(stopped.run_id),
                entities=stopped.entities,
            )

    return handle
