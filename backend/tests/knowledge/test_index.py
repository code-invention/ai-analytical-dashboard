import uuid
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.ai_provider import EmbedResult, Usage
from aiad.knowledge.chunking import MAX_CHARS, chunk_text
from aiad.knowledge.index_job import enqueue_reindex, make_index_handler
from aiad.sync.queue import Job
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, role_url

PAGE = "0123456789abcdef0123456789abcdef"
OTHER_PAGE = "fedcba9876543210fedcba9876543210"
DASHED = "01234567-89ab-cdef-0123-456789abcdef"


class FakeProvider:
    """Deterministic embedder: no network, one 1536-dim vector per text."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    async def embed(self, texts: Any) -> EmbedResult:
        self.calls.append(list(texts))
        vectors = tuple((float(len(t) % 7), *([0.0] * 1535)) for t in texts)
        return EmbedResult(vectors, Usage(1, 0, Decimal(0)))


def open_with(fetch: Any) -> Any:
    """An open_fetch that yields `fetch` for any tenant."""

    @asynccontextmanager
    async def open_fetch(_tenant_id: str) -> AsyncIterator[Any]:
        yield fetch

    return open_fetch


def make_fetch(pages: dict[str, str]) -> Any:
    async def fetch(page_id: str) -> dict[str, Any]:
        return {"text": pages[page_id]} if page_id in pages else {}

    return open_with(fetch)


def make_job(page: str, source: str = "notion", entity: str = "document") -> Job:
    payload = {"source": source, "entity": entity, "entity_id": page, "action": "updated"}
    return Job(uuid.uuid4(), TENANT, "high", "index.update", payload, 1, 5, "w")


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    engine = create_engine(migrated_url)
    yield engine
    with engine.begin() as conn:
        for table in ("core.document_chunk", "core.document", "app.excluded_page", "app.job"):
            conn.execute(text(f"DELETE FROM {table}"))  # noqa: S608
    engine.dispose()


@pytest.fixture
async def worker(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=2)
    yield engine
    await engine.dispose()


def seed_document(owner: Engine, page: str = PAGE) -> uuid.UUID:
    with owner.begin() as conn:
        client = conn.execute(
            text(
                "INSERT INTO core.client (tenant_id, source, source_id, name)"
                " VALUES (:t, 'notion', :c, 'Synthetic Client') RETURNING id"
            ),
            {"t": TENANT, "c": f"c-{uuid.uuid4().hex[:6]}"},
        ).scalar_one()
        return conn.execute(  # type: ignore[no-any-return]
            text(
                "INSERT INTO core.document (tenant_id, source, source_id, title, client_id,"
                " last_edited_at) VALUES (:t, 'notion', :p, 'Synthetic page', :c,"
                " '2026-11-03T10:00:00Z') RETURNING id"
            ),
            {"t": TENANT, "p": page, "c": client},
        ).scalar_one()


def chunks(owner: Engine, tenant: str = TENANT) -> list[Any]:
    with owner.connect() as conn:
        return list(
            conn.execute(
                text(
                    "SELECT source_id, content, client_id, doc_date, document_id,"
                    " embedding IS NOT NULL AS has_vec, tsv::text AS tsv"
                    " FROM core.document_chunk WHERE tenant_id = :t ORDER BY source_id"
                ),
                {"t": tenant},
            )
        )


async def run(worker: AsyncEngine, pages: dict[str, str], page: str = PAGE) -> FakeProvider:
    provider = FakeProvider()
    handler = make_index_handler(provider, make_fetch(pages))
    job = make_job(page)
    await run_job(worker, TENANT, lambda s: handler(s, job))
    return provider


@pytest.mark.req("REQ-021")
def test_req021_chunks_split_long_text_and_keep_short_text_whole() -> None:
    assert chunk_text("  \n \n") == []
    assert chunk_text("one\n\ntwo") == ["one\ntwo"]
    parts = chunk_text(" ".join(["word"] * 1000))
    assert len(parts) > 1
    assert all(len(p) <= MAX_CHARS for p in parts)


@pytest.mark.req("REQ-021")
@pytest.mark.integration
async def test_req021_chunks_are_stored_with_embedding_tsvector_and_tags(
    owner: Engine, worker: AsyncEngine
) -> None:
    doc_id = seed_document(owner)
    await run(worker, {PAGE: "Kickoff notes for the synthetic project."})
    [row] = chunks(owner)
    assert row.source_id == f"{PAGE}:0"
    assert row.has_vec and "kickoff" in row.tsv
    assert row.document_id == doc_id and row.client_id is not None
    assert str(row.doc_date) == "2026-11-03"


@pytest.mark.req("REQ-021")
@pytest.mark.integration
async def test_req021_changed_page_keeps_only_current_chunks(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed_document(owner)
    await run(worker, {PAGE: "\n".join(f"paragraph {n} " + "x" * 900 for n in range(6))})
    assert len(chunks(owner)) > 2
    await run(worker, {PAGE: "Short new text."})
    assert [c.content for c in chunks(owner)] == ["Short new text."]


@pytest.mark.req("REQ-021")
@pytest.mark.req("REQ-057")
@pytest.mark.integration
async def test_req021_excluded_page_has_no_chunks_and_is_not_fetched(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed_document(owner)
    await run(worker, {PAGE: "Secret synthetic text."})
    assert len(chunks(owner)) == 1
    with owner.begin() as conn:
        conn.execute(
            text("INSERT INTO app.excluded_page (tenant_id, page_id) VALUES (:t, :p)"),
            {"t": TENANT, "p": PAGE},
        )
    provider = FakeProvider()

    async def must_not_fetch(page_id: str) -> dict[str, Any]:
        raise AssertionError("an excluded page was fetched")

    handler = make_index_handler(provider, open_with(must_not_fetch))
    job = make_job(DASHED)  # Notion sends dashed IDs
    await run_job(worker, TENANT, lambda s: handler(s, job))
    assert chunks(owner) == [] and provider.calls == []


@pytest.mark.req("REQ-009")
@pytest.mark.integration
async def test_req009_deleted_page_loses_its_chunks_and_others_stay(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed_document(owner)
    seed_document(owner, OTHER_PAGE)
    pages = {PAGE: "First page text.", OTHER_PAGE: "Second page text."}
    await run(worker, pages, PAGE)
    await run(worker, pages, OTHER_PAGE)
    await run(worker, {}, PAGE)  # the source no longer returns the page
    assert [c.source_id for c in chunks(owner)] == [f"{OTHER_PAGE}:0"]


@pytest.mark.req("REQ-021")
@pytest.mark.integration
async def test_req021_failed_embedding_keeps_the_old_chunks(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed_document(owner)
    await run(worker, {PAGE: "Old text."})

    class Broken:
        async def embed(self, texts: Any) -> EmbedResult:
            raise RuntimeError("provider down")

    handler = make_index_handler(Broken(), make_fetch({PAGE: "New text."}))
    job = make_job(PAGE)
    with pytest.raises(RuntimeError):
        await run_job(worker, TENANT, lambda s: handler(s, job))
    assert [c.content for c in chunks(owner)] == ["Old text."]


@pytest.mark.req("REQ-021")
@pytest.mark.integration
async def test_req021_other_sources_are_ignored_and_tenants_stay_apart(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed_document(owner)
    provider = FakeProvider()
    handler = make_index_handler(provider, make_fetch({PAGE: "text"}))
    job = make_job(PAGE, source="jira", entity="issue")
    await run_job(worker, TENANT, lambda s: handler(s, job))
    assert provider.calls == []
    await run(worker, {PAGE: "Tenant one text."})
    assert chunks(owner, OTHER_TENANT) == []


@pytest.mark.req("REQ-021")
@pytest.mark.integration
async def test_req021_reindex_queues_every_page_on_the_low_lane(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed_document(owner)
    seed_document(owner, OTHER_PAGE)
    assert await run_job(worker, TENANT, lambda s: enqueue_reindex(s, TENANT)) == 2
    assert await run_job(worker, TENANT, lambda s: enqueue_reindex(s, TENANT)) == 0
    with owner.connect() as conn:
        lanes = conn.execute(text("SELECT DISTINCT lane FROM app.job")).scalars().all()
    assert lanes == ["low"]


@pytest.mark.req("REQ-009")
@pytest.mark.integration
async def test_req009_deleted_event_removes_chunks_without_fetch_or_embedding(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed_document(owner)
    await run(worker, {PAGE: "Old text."})
    provider = FakeProvider()

    async def must_not_fetch(page_id: str) -> dict[str, Any]:
        raise AssertionError("a deleted page was fetched")

    handler = make_index_handler(provider, open_with(must_not_fetch))
    job = make_job(PAGE)
    job.payload["action"] = "deleted"
    await run_job(worker, TENANT, lambda s: handler(s, job))
    assert chunks(owner) == [] and provider.calls == []


@pytest.mark.req("REQ-021")
@pytest.mark.integration
async def test_req021_date_tag_falls_back_to_the_fetched_page_edit_time(
    owner: Engine, worker: AsyncEngine
) -> None:
    async def fetch(page_id: str) -> dict[str, Any]:
        return {"text": "No document row yet.", "last_edited": "2026-10-05T08:30:00.000Z"}

    handler = make_index_handler(FakeProvider(), open_with(fetch))
    job = make_job(PAGE)
    await run_job(worker, TENANT, lambda s: handler(s, job))
    [row] = chunks(owner)
    assert str(row.doc_date) == "2026-10-05" and row.document_id is None


@pytest.mark.req("REQ-057")
@pytest.mark.integration
async def test_req057_the_fetcher_opens_for_the_job_tenant_and_not_for_excluded_or_deleted_pages(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed_document(owner)
    opened_for: list[str] = []

    @asynccontextmanager
    async def open_fetch(tenant_id: str) -> AsyncIterator[Any]:
        opened_for.append(tenant_id)

        async def fetch(_page_id: str) -> dict[str, Any]:
            return {"text": "Synthetic text."}

        yield fetch

    handler = make_index_handler(FakeProvider(), open_fetch)
    await run_job(worker, TENANT, lambda s: handler(s, make_job(PAGE)))
    assert opened_for == [TENANT]
    gone = make_job(PAGE)
    gone.payload["action"] = "deleted"
    await run_job(worker, TENANT, lambda s: handler(s, gone))
    with owner.begin() as conn:
        conn.execute(
            text("INSERT INTO app.excluded_page (tenant_id, page_id) VALUES (:t, :p)"),
            {"t": TENANT, "p": OTHER_PAGE},
        )
    await run_job(worker, TENANT, lambda s: handler(s, make_job(OTHER_PAGE)))
    assert opened_for == [TENANT]


@pytest.mark.req("REQ-021")
@pytest.mark.integration
async def test_req021_a_fetcher_that_cannot_open_fails_the_job_and_keeps_the_chunks(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed_document(owner)
    await run(worker, {PAGE: "Old text."})

    @asynccontextmanager
    async def no_credentials(_tenant_id: str) -> AsyncIterator[Any]:
        raise LookupError("no credentials stored for this source")
        yield

    handler = make_index_handler(FakeProvider(), no_credentials)
    with pytest.raises(LookupError):
        await run_job(worker, TENANT, lambda s: handler(s, make_job(PAGE)))
    assert [c.content for c in chunks(owner)] == ["Old text."]
