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
"""

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.admin.excluded_pages import SOURCE as TEAMOS_SOURCE
from aiad.admin.excluded_pages import normalize_page_id
from aiad.metrics.refresh import refresh_hours, refresh_issues
from aiad.sync.backfill import OpenConnector
from aiad.sync.queue import Job
from aiad.sync.raw_writer import WriteCounts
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
    ("hubspot", "company"): "core.company",
    ("hubspot", "deal"): "core.deal",
}
# Entities whose text is indexed as chunks `<source_id>:<n>` in core.document_chunk.
CHUNKED = frozenset({("notion", "document"), ("jira", "issue")})
# TeamOS stores a page as a client, a project and a document row under the same page ID.
PAGE_ENTITIES = ("client", "project", "document")
# A MOCO user becomes a person with an identity; the person goes when no identity is left.
PERSON_ENTITY = ("moco", "user")

_NOW = text("SELECT now()")
_EXCLUDED = text("SELECT page_id FROM app.excluded_page")
_STORED = text(
    "SELECT source_id, synced_at < :started AS settled FROM raw.record"
    " WHERE tenant_id = current_setting('app.tenant_id') AND source = :s AND entity = :e"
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
) -> set[str]:
    rows = await session.execute(_STORED, {"s": source, "e": entity, "started": started})
    return {row.source_id for row in rows if row.settled and row.source_id not in keep}


async def _purge(
    session: AsyncSession,
    source: str,
    listed: Mapping[str, frozenset[str]],
    started: datetime,
) -> dict[str, Purged]:
    stale = {
        entity: await _stale(session, source, entity, keep, started)
        for entity, keep in listed.items()
    }
    if source == TEAMOS_SOURCE:
        # Read now, not when the job was queued: a page added during the run is purged too.
        excluded = {normalize_page_id(p) for p in (await session.execute(_EXCLUDED)).scalars()}
        for entity in PAGE_ENTITIES:
            stale.setdefault(entity, set()).update(excluded)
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
        elif (source, entity) == PERSON_ENTITY:
            done.core = await _delete_people(session, source, ids)
        result = await session.execute(_DELETE_RAW, {"s": source, "e": entity, "ids": ids})
        done.raw = int(result.rowcount)  # type: ignore[attr-defined]
    if any(p.core for p in purged.values()):
        # Rebuild the curated tables here, so no stale number outlives the purge.
        await refresh_hours(session)
        await refresh_issues(session)
    return purged


async def run_reconcile(
    engine: AsyncEngine, tenant_id: str, source: str, open_connector: OpenConnector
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

        async def purge(session: AsyncSession) -> dict[str, Purged]:
            return await _purge(session, source, listed, started)

        purged = await run_job(engine, tenant_id, purge)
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


def make_reconcile_handler(engine: AsyncEngine, open_connector: OpenConnector) -> Handler:
    """The `sync.reconcile` handler; it runs its own transactions, not the job session."""

    async def handle(_: AsyncSession, job: Job) -> None:
        await run_reconcile(engine, job.tenant_id, str(job.payload["source"]), open_connector)

    return handle
