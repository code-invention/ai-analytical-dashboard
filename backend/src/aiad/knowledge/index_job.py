"""TeamOS index job: chunk, embed and tag page text (AIAD-145, REQ-021, REQ-057, REQ-009).

The `index.update` job (outbox event of a `document`) replaces the chunks of one page. An
excluded, deleted or unreadable page ends with no chunks. The exclusion list is read when the
job runs, so a page excluded after the event was queued is still removed. Delete and insert
share one transaction, so a failed embedding leaves the old chunks. A paused source skips only
the read of a page (REQ-095): its deleted and excluded pages still lose their chunks. Page text
is never logged.
"""

import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import date, datetime
from typing import Any, Protocol

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.admin.excluded_pages import SOURCE, normalize_page_id
from aiad.ai_provider import EmbedResult
from aiad.knowledge.chunking import chunk_text
from aiad.sync.connector_config import source_paused
from aiad.sync.queue import Job, enqueue

log = structlog.get_logger()
EMBED_BATCH = 64
KIND = "index.update"


class Embedder(Protocol):
    """The part of ModelProvider the index needs."""

    async def embed(self, texts: Sequence[str]) -> EmbedResult: ...


# An empty mapping means the page is excluded, deleted, trashed or not shared with the
# integration. It must also be empty for a page with an excluded ancestor, so the wiring must
# use TeamOsConnector.live_lookup, which checks the ancestors (REQ-057).
PageFetcher = Callable[[str], Awaitable[Mapping[str, Any]]]

# Opens the fetcher of one tenant; a setup failure (no credentials) raises before any fetch.
OpenFetcher = Callable[[str], AbstractAsyncContextManager[PageFetcher]]

_LOCK = text(
    "SELECT pg_advisory_xact_lock(hashtext('aiad.index:' || current_setting('app.tenant_id')"
    " || ':' || :page_id))"
)
_EXCLUDED = text(
    "SELECT 1 FROM app.excluded_page WHERE tenant_id = current_setting('app.tenant_id')"
    " AND page_id = :page_id"
)
_DOCUMENT = text(
    "SELECT id, client_id, project_id, last_edited_at::date AS doc_date FROM core.document"
    " WHERE tenant_id = current_setting('app.tenant_id') AND source = :source"
    " AND source_id = :page_id"
)
_DELETE = text(
    "DELETE FROM core.document_chunk WHERE tenant_id = current_setting('app.tenant_id')"
    " AND source = :source AND starts_with(source_id, :prefix)"
)
_INSERT = text(
    "INSERT INTO core.document_chunk (tenant_id, source, source_id, document_id, chunk_index,"
    " content, embedding, client_id, project_id, doc_date) VALUES"
    " (current_setting('app.tenant_id'), :source, :source_id, :document_id, :chunk_index,"
    " :content, CAST(:embedding AS vector), :client_id, :project_id, :doc_date)"
)
_ALL_PAGES = text(
    "SELECT source_id FROM core.document"
    " WHERE tenant_id = current_setting('app.tenant_id') AND source = :source ORDER BY source_id"
)


def _edited_date(page: Mapping[str, Any]) -> date | None:
    value = page.get("last_edited")
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date() if value else None
    except ValueError:
        return None


def _vector(values: tuple[float, ...]) -> str:
    return "[" + ",".join(repr(v) for v in values) + "]"


async def index_page(
    session: AsyncSession,
    provider: Embedder,
    fetch: PageFetcher,
    page_ref: str,
    *,
    deleted: bool = False,
) -> tuple[int, bool]:
    """Replace the chunks of one page; returns how many chunks it has now and if it was cut."""
    page_id = normalize_page_id(page_ref)
    # Two overlapping jobs for one page would both delete and insert the same chunk IDs.
    await session.execute(_LOCK, {"page_id": page_id})
    # The ":" ends the prefix, so one page never matches the chunks of another.
    await session.execute(_DELETE, {"source": SOURCE, "prefix": f"{page_id}:"})
    if deleted or (await session.execute(_EXCLUDED, {"page_id": page_id})).first() is not None:
        return 0, False
    page = await fetch(page_id)
    chunks = chunk_text(str(page.get("text") or ""))
    truncated = bool(page.get("truncated"))
    if not chunks:
        return 0, truncated
    doc = (await session.execute(_DOCUMENT, {"source": SOURCE, "page_id": page_id})).mappings()
    tags = doc.first()
    doc_date = tags["doc_date"] if tags else _edited_date(page)
    vectors: list[tuple[float, ...]] = []
    for start in range(0, len(chunks), EMBED_BATCH):
        vectors.extend((await provider.embed(chunks[start : start + EMBED_BATCH])).vectors)
    if len(vectors) != len(chunks):
        raise ValueError("embedding count does not match chunk count")
    for index, (content, vector) in enumerate(zip(chunks, vectors, strict=True)):
        await session.execute(
            _INSERT,
            {
                "source": SOURCE,
                "source_id": f"{page_id}:{index}",
                "document_id": tags["id"] if tags else None,
                "chunk_index": index,
                "content": content,
                "embedding": _vector(vector),
                "client_id": tags["client_id"] if tags else None,
                "project_id": tags["project_id"] if tags else None,
                "doc_date": doc_date,
            },
        )
    return len(chunks), truncated


def make_index_handler(
    provider: Embedder, open_fetch: OpenFetcher
) -> Callable[[AsyncSession, Job], Awaitable[None]]:
    """Build the `index.update` handler; the worker registers it with its provider and fetcher.

    The fetcher belongs to the job's tenant and opens only when the page is read, so a deleted
    or excluded page never opens a connector.
    """

    async def handle(session: AsyncSession, job: Job) -> None:
        # Only a TeamOS document event is ours; the outbox also carries other sources.
        if job.payload.get("source") != SOURCE or job.payload.get("entity") != "document":
            return
        # A paused source makes no source request (REQ-095). A deleted or excluded page needs
        # none, so its chunks still go (REQ-057, REQ-077); only a read of the page waits. The
        # skipped job ends as done: not failed and not retried, because a pause is no error.
        # The next page event or a reindex after the resume indexes the page again.
        if (
            await source_paused(session, SOURCE)
            and job.payload.get("action") != "deleted"
            and (
                await session.execute(
                    _EXCLUDED, {"page_id": normalize_page_id(str(job.payload["entity_id"]))}
                )
            ).first()
            is None
        ):
            return

        async def fetch(page_id: str) -> Mapping[str, Any]:
            async with open_fetch(job.tenant_id) as fetcher:
                return await fetcher(page_id)

        count, truncated = await index_page(
            session,
            provider,
            fetch,
            str(job.payload["entity_id"]),
            deleted=job.payload.get("action") == "deleted",
        )
        log.info("teamos_page_indexed", tenant_id=job.tenant_id, chunks=count, truncated=truncated)

    return handle


async def enqueue_reindex(session: AsyncSession, tenant_id: str) -> int:
    """Queue a re-embed of every stored page on the low lane, so it never delays a sync."""
    queued = 0
    for page_id in (await session.execute(_ALL_PAGES, {"source": SOURCE})).scalars().all():
        payload = {
            "event_id": str(uuid.uuid4()),
            "source": SOURCE,
            "entity": "document",
            "entity_id": page_id,
            "action": "updated",
        }
        if await enqueue(
            session, tenant_id, KIND, "low", payload=payload, dedupe_key=f"{KIND}:reindex:{page_id}"
        ):
            queued += 1
    return queued
