"""Map TeamOS records (source `notion`) from one page into `core` (REQ-005, REQ-016, REQ-077).

Input is filtered through the connector allowlist again, so an unfiltered payload cannot reach
`core`. Upserts are keyed on (tenant, source, source_id), so a re-run creates no duplicates.
A new document, or one with a new edit time, publishes one outbox event in the same
transaction (AIAD-276), so the index job runs once per edit. Runs in the worker session, which
carries the tenant context (RLS). A link to a row of a
later page stays NULL; `map_deferred_links` sets it at run end.
"""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import structlog
from sqlalchemy import exists, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.connectors.teamos.connector import SOURCE
from aiad.connectors.teamos.mapping import ALLOWLISTS, SECTION_FIELDS
from aiad.model.core import Client, Document, Project
from aiad.model.raw import Record
from aiad.safe_text import TEAM_FIELDS, clean_section, clean_team
from aiad.safe_url import safe_url
from aiad.sync.contract import RawRecord
from aiad.sync.outbox import Action, Event, publish
from aiad.sync.raw_writer import filter_payload

logger = structlog.get_logger()
# Bounds the rows linked per call.
_LINK_LIMIT = 1000
_KEY = ["tenant_id", "source", "source_id"]
# Fixed namespace: the same page and edit time always give the same event ID.
_EVENT_NAMESPACE = uuid.UUID("5c1d9f0e-6a43-4d0b-9a57-2f6f1b8e7c11")

Payload = Mapping[str, Any]


@dataclass
class CoreCounts:
    upserted: int = 0
    # Records without a name or title; the core columns are NOT NULL.
    skipped: int = 0


def _text(payload: Payload, field: str) -> str | None:
    value = payload.get(field)
    return (value.strip() or None) if isinstance(value, str) else None


def _edited(payload: Payload) -> datetime | None:
    value = payload.get("last_edited")
    if not isinstance(value, str):
        return None
    try:
        edited = datetime.fromisoformat(value)
    except ValueError:
        # A bad timestamp is unknown, not a reason to fail every retry of the page.
        return None
    return edited if edited.tzinfo else edited.replace(tzinfo=UTC)


async def _upsert(
    session: AsyncSession, model: Any, rows: Sequence[dict[str, Any]], columns: Sequence[str]
) -> None:
    if not rows:
        return
    stmt = insert(model).values(list(rows))
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=_KEY, set_={c: getattr(stmt.excluded, c) for c in columns}
        )
    )


async def _ids(
    session: AsyncSession, tenant_id: str, model: type[Client] | type[Project], refs: set[str]
) -> dict[str, uuid.UUID]:
    if not refs:
        return {}
    query = select(model.source_id, model.id).where(
        model.tenant_id == tenant_id, model.source == SOURCE, model.source_id.in_(refs)
    )
    return {k: v for k, v in (await session.execute(query)).all()}


async def _edit_times(
    session: AsyncSession, tenant_id: str, refs: set[str]
) -> dict[str, datetime | None]:
    """Edit time of the documents that already exist; a missing key is a new document."""
    if not refs:
        return {}
    query = select(Document.source_id, Document.last_edited_at).where(
        Document.tenant_id == tenant_id, Document.source == SOURCE, Document.source_id.in_(refs)
    )
    return {k: v for k, v in (await session.execute(query)).all()}


def _date(value: Any) -> date | None:
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _links(value: Any) -> dict[str, str] | None:
    """The stored links, checked again; None when there is no valid link."""
    if not isinstance(value, Mapping):
        return None
    links = {k: u for k, v in value.items() if (u := safe_url(v)) is not None}
    return links or None


def _team(value: Any) -> list[dict[str, str | None]] | None:
    """The raw lists (one per field) as rows, cleaned again; None when there is no row."""
    if not isinstance(value, Mapping):
        return None
    columns: dict[str, list[Any]] = {
        f: v if isinstance(v := value.get(f), list) else [] for f in TEAM_FIELDS
    }
    size = max(len(c) for c in columns.values())
    rows = [{f: c[i] if i < len(c) else None for f, c in columns.items()} for i in range(size)]
    return clean_team(rows)


def _derived(row: Mapping[str, Any]) -> bool:
    return str(row["source_id"]).startswith("name:")


def _first(client_ids: Any, clients: Mapping[str, uuid.UUID]) -> uuid.UUID | None:
    if not isinstance(client_ids, list):
        return None
    return next((clients[c] for c in client_ids if c in clients), None)


async def map_teamos(
    session: AsyncSession, tenant_id: str, records: Sequence[RawRecord]
) -> CoreCounts:
    """Write one page into core: clients first, then projects, then documents."""
    # Keyed by source ID: the last record of a repeated key wins, as in write_raw.
    items: dict[str, dict[str, dict[str, Any]]] = {e: {} for e in ALLOWLISTS}
    for record in records:
        allowlist = ALLOWLISTS.get(record.entity)
        if allowlist is None:
            raise ValueError(f"teamos does not map entity {record.entity!r}")
        items[record.entity][record.source_id] = filter_payload(allowlist, dict(record.payload))

    counts = CoreCounts()
    key = {"tenant_id": tenant_id, "source": SOURCE}

    client_rows = [
        {**key, "source_id": i, "name": name}
        for i, p in items["client"].items()
        if (name := _text(p, "name"))
    ]
    counts.skipped += len(items["client"]) - len(client_rows)
    await _upsert(session, Client, [r for r in client_rows if not _derived(r)], ["name"])
    # A client derived from a project row keeps its stored display name (first seen wins).
    derived = [r for r in client_rows if _derived(r)]
    if derived:
        await session.execute(
            insert(Client).values(derived).on_conflict_do_nothing(index_elements=_KEY)
        )

    refs = {c for p in items["project"].values() for c in p.get("client_ids") or [] if c}
    clients = await _ids(session, tenant_id, Client, refs)
    project_rows = [
        {
            **key,
            "source_id": i,
            "name": name,
            "status": p.get("status"),
            "client_id": _first(p.get("client_ids"), clients),
            "start_date": _date(p.get("start_date")),
            "links": _links(p.get("links")),
            "team": _team(p.get("team")),
            **{f: clean_section(p.get(f)) for f in SECTION_FIELDS},
        }
        for i, p in items["project"].items()
        if (name := _text(p, "name"))
    ]
    counts.skipped += len(items["project"]) - len(project_rows)
    await _upsert(
        session,
        Project,
        project_rows,
        ["name", "status", "client_id", "start_date", "links", "team", *SECTION_FIELDS],
    )

    # A document of a client or project page links to that page's own row.
    wanted = set(items["document"])
    clients = await _ids(session, tenant_id, Client, wanted)
    projects = await _ids(session, tenant_id, Project, wanted)
    document_rows = [
        {
            **key,
            "source_id": i,
            "title": title,
            "url": p.get("url"),
            "last_edited_at": _edited(p),
            "client_id": clients.get(i) if p.get("kind") == "client" else None,
            "project_id": projects.get(i) if p.get("kind") == "project" else None,
        }
        for i, p in items["document"].items()
        if (title := _text(p, "title"))
    ]
    counts.skipped += len(items["document"]) - len(document_rows)
    columns = ["title", "url", "last_edited_at", "client_id", "project_id"]
    known = await _edit_times(
        session, tenant_id, set(items["document"]) & {str(r["source_id"]) for r in document_rows}
    )
    await _upsert(session, Document, document_rows, columns)
    for row in document_rows:
        page_id = str(row["source_id"])
        if page_id in known and known[page_id] == row["last_edited_at"]:
            continue
        event_id = uuid.uuid5(_EVENT_NAMESPACE, f"{tenant_id}:{page_id}:{row['last_edited_at']}")
        action: Action = "updated" if page_id in known else "created"
        event = Event(event_id, tenant_id, SOURCE, "document", page_id, action, datetime.now(UTC))
        await publish(session, event)

    counts.upserted = len(client_rows) + len(project_rows) + len(document_rows)
    if counts.skipped:
        logger.info("teamos_records_skipped", skipped=counts.skipped)
    return counts


async def map_deferred_links(
    session: AsyncSession, tenant_id: str, *, limit: int = _LINK_LIMIT
) -> int:
    """Set the links a page left NULL because the target came on a later page; once per run."""
    linked = 0
    query = (
        select(Project.id, Record.payload["client_ids"])
        .join(
            Record,
            (Record.tenant_id == Project.tenant_id)
            & (Record.source == Project.source)
            & (Record.source_id == Project.source_id)
            & (Record.entity == "project"),
        )
        .where(
            Project.tenant_id == tenant_id,
            Project.source == SOURCE,
            Project.client_id.is_(None),
            # Only projects that can link now, so the others never use up the limit.
            exists().where(
                Client.tenant_id == tenant_id,
                Client.source == SOURCE,
                Record.payload["client_ids"].contains(func.to_jsonb(Client.source_id)),
            ),
        )
        .order_by(Project.source_id)
        .limit(limit)
    )
    pending = (await session.execute(query)).all()
    refs = {c for _, ids in pending if isinstance(ids, list) for c in ids}
    clients = await _ids(session, tenant_id, Client, refs)
    for project_id, ids in pending:
        client_id = _first(ids, clients)
        if client_id is not None:
            await session.execute(
                update(Project).where(Project.id == project_id).values(client_id=client_id)
            )
            linked += 1

    for column, target in (("client_id", Client), ("project_id", Project)):
        pending_docs = (
            select(Document.id, target.id)
            .join(
                target,
                (target.tenant_id == Document.tenant_id)
                & (target.source == Document.source)
                & (target.source_id == Document.source_id),
            )
            .where(
                Document.tenant_id == tenant_id,
                Document.source == SOURCE,
                getattr(Document, column).is_(None),
            )
            .order_by(Document.source_id)
            .limit(limit)
        )
        for document_id, target_id in (await session.execute(pending_docs)).all():
            await session.execute(
                update(Document).where(Document.id == document_id).values({column: target_id})
            )
            linked += 1
    return linked
