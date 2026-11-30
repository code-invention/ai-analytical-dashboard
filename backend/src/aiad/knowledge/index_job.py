"""TeamOS index job: chunk, embed and tag page text (AIAD-145, REQ-021, REQ-057, REQ-009).

The `index.update` job (outbox event of a `document`) replaces the chunks of one page. An
excluded, deleted or unreadable page ends with no chunks. The exclusion list is read when the
job runs, so a page excluded after the event was queued is still removed. Delete and insert
share one transaction, so a failed embedding leaves the old chunks. Page text is never logged.
"""

import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any, Protocol

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.admin.excluded_pages import SOURCE, normalize_page_id
from aiad.ai_provider import EmbedResult
from aiad.knowledge.chunking import chunk_text
from aiad.sync.queue import Job, enqueue

log = structlog.get_logger()
EMBED_BATCH = 64
KIND = "index.update"


class Embedder(Protocol):
    """The part of ModelProvider the index needs."""

    async def embed(self, texts: Sequence[str]) -> EmbedResult: ...


# An empty mapping means the page is excluded, deleted or not shared with the integration.
PageFetcher = Callable[[str], Awaitable[Mapping[str, Any]]]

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


def _vector(values: tuple[float, ...]) -> str:
    return "[" + ",".join(repr(v) for v in values) + "]"


async def index_page(
    session: AsyncSession, provider: Embedder, fetch: PageFetcher, page_ref: str
) -> int:
    """Replace the chunks of one page; returns how many chunks it has now."""
    page_id = normalize_page_id(page_ref)
    # The ":" ends the prefix, so one page never matches the chunks of another.
    await session.execute(_DELETE, {"source": SOURCE, "prefix": f"{page_id}:"})
    if (await session.execute(_EXCLUDED, {"page_id": page_id})).first() is not None:
        return 0
    page = await fetch(page_id)
    chunks = chunk_text(str(page.get("text") or ""))
    if not chunks:
        return 0
    doc = (await session.execute(_DOCUMENT, {"source": SOURCE, "page_id": page_id})).mappings()
    tags = doc.first()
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
                "doc_date": tags["doc_date"] if tags else None,
            },
        )
    return len(chunks)


def make_index_handler(
    provider: Embedder, fetch: PageFetcher
) -> Callable[[AsyncSession, Job], Awaitable[None]]:
    """Build the `index.update` handler; the worker registers it with its provider and fetcher."""

    async def handle(session: AsyncSession, job: Job) -> None:
        # Only a TeamOS document event is ours; the outbox also carries other sources.
        if job.payload.get("source") != SOURCE or job.payload.get("entity") != "document":
            return
        count = await index_page(session, provider, fetch, str(job.payload["entity_id"]))
        log.info("teamos_page_indexed", tenant_id=job.tenant_id, chunks=count)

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
