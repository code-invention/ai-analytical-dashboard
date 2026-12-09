"""A TeamOS sync page reaches the index: outbox, dispatch, worker handler, fake Notion server."""

import base64
import json
from collections.abc import Callable, Iterator
from datetime import timedelta
from typing import Any

import httpx
import pytest
import respx
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.connectors.teamos.connector import SOURCE
from aiad.connectors.teamos.core_mapping import map_teamos
from aiad.knowledge.index_job import KIND, make_index_handler
from aiad.sync.contract import RawRecord
from aiad.sync.credentials import seal
from aiad.sync.factories import make_open_connector
from aiad.sync.outbox import dispatch
from aiad.sync.queue import Job, claim, enqueue
from aiad.sync.worker import ALL_LANES, process
from aiad.tenancy.worker import run_job
from aiad.worker import make_open_fetcher
from db.conftest import migrated_url, owner_url  # noqa: F401
from knowledge.test_index import FakeProvider
from sync.conftest import TENANT, worker_engine  # noqa: F401
from sync.recorder import CallRecorder

pytestmark = pytest.mark.integration
KEY = base64.b64encode(bytes(range(32))).decode()
PAGE = "0123456789abcdef0123456789abcdef"
ANCESTOR = "fedcba9876543210fedcba9876543210"
CONFIG = {"projectsDatabaseId": "a" * 32, "clientsDatabaseId": "b" * 32}
SETTINGS = Settings(aiad_env="dev", credentials_encryption_key=SecretStr(KEY))
LEASE = timedelta(minutes=5)
FIRST_EDIT = "2026-11-30T10:15:00.000Z"
WIPED = (
    "core.document_chunk",
    "core.document",
    "core.client",
    "app.excluded_page",
    "app.job",
    "app.outbox_event",
    "app.connector_credential",
    "app.connector",
)


def document(edited: str) -> list[RawRecord]:
    payload = {"title": "Synthetic page", "url": None, "last_edited": edited, "kind": "client"}
    client = RawRecord("client", PAGE, {"name": "Synthetic Client"})
    return [client, RawRecord("document", PAGE, payload)]


def respond(parent: dict[str, Any]) -> Callable[[httpx.Request], httpx.Response]:
    def handle(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == f"/v1/pages/{PAGE}":
            body = {"id": PAGE, "parent": parent, "last_edited_time": FIRST_EDIT}
            return httpx.Response(200, json=body)
        if path == f"/v1/pages/{ANCESTOR}":
            return httpx.Response(200, json={"id": ANCESTOR, "parent": {"type": "workspace"}})
        if path == f"/v1/blocks/{PAGE}/children":
            block = {"type": "paragraph", "paragraph": {"rich_text": [{"plain_text": "Notes."}]}}
            return httpx.Response(200, json={"results": [block], "has_more": False})
        return httpx.Response(404, json={})

    return handle


def notion(parent: dict[str, Any]) -> Iterator[CallRecorder]:
    recorder = CallRecorder(respond(parent))
    with respx.mock(assert_all_called=False) as router:
        recorder.install(router)
        yield recorder


@pytest.fixture
def server() -> Iterator[CallRecorder]:
    yield from notion({"type": "workspace"})


@pytest.fixture
def server_under_ancestor() -> Iterator[CallRecorder]:
    yield from notion({"type": "page_id", "page_id": ANCESTOR})


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    engine = create_engine(migrated_url)

    def wipe() -> None:
        with engine.begin() as conn:
            for table in WIPED:
                conn.execute(text(f"DELETE FROM {table}"))  # noqa: S608

    wipe()
    yield engine
    wipe()
    engine.dispose()


def seed_connector(owner: Engine) -> None:
    sealed = seal(base64.b64decode(KEY), TENANT, SOURCE, {"secret": "synthetic-token"})
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, config)"
                " VALUES (:t, :s, CAST(:c AS jsonb))"
            ),
            {"t": TENANT, "s": SOURCE, "c": json.dumps(CONFIG)},
        )
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext)"
                " VALUES (:t, :s, :b)"
            ),
            {"t": TENANT, "s": SOURCE, "b": sealed},
        )


async def sync_page(engine: AsyncEngine, edited: str = FIRST_EDIT) -> None:
    async def job(session: AsyncSession) -> None:
        await map_teamos(session, TENANT, document(edited))

    await run_job(engine, TENANT, job)


async def run_index_jobs(engine: AsyncEngine, provider: FakeProvider) -> list[Job]:
    open_fetcher = make_open_fetcher(make_open_connector(engine, SETTINGS))
    registry = {KIND: make_index_handler(provider, open_fetcher)}
    jobs: list[Job] = []
    while (job := await claim(engine, "w", ALL_LANES, LEASE)) is not None:
        await process(engine, registry, job, LEASE)
        jobs.append(job)
    return jobs


def query(owner: Engine, sql: str) -> list[Any]:
    with owner.connect() as conn:
        return [tuple(row) for row in conn.execute(text(sql))]


@pytest.mark.req("REQ-021")
async def test_req021_a_synced_page_is_indexed_with_its_tags_and_a_second_sync_embeds_nothing(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    server: CallRecorder,
) -> None:
    provider = FakeProvider()
    seed_connector(owner)
    await sync_page(worker_engine)
    assert query(owner, "SELECT count(*) FROM app.outbox_event") == [(1,)]
    assert await dispatch(worker_engine) == 1
    await run_index_jobs(worker_engine, provider)
    sql = "SELECT content, client_id IS NOT NULL, doc_date::text FROM core.document_chunk"
    assert query(owner, sql) == [("Notes.", True, "2026-11-30")]
    assert len(provider.calls) == 1

    await sync_page(worker_engine)  # same last_edited: no event, no job, no embedding
    assert await dispatch(worker_engine) == 0
    assert await run_index_jobs(worker_engine, provider) == []
    assert len(provider.calls) == 1


@pytest.mark.req("REQ-057")
async def test_req057_a_page_under_an_excluded_ancestor_gets_no_chunks_and_no_block_request(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    server_under_ancestor: CallRecorder,
) -> None:
    provider = FakeProvider()
    seed_connector(owner)
    with owner.begin() as conn:
        conn.execute(
            text("INSERT INTO app.excluded_page (tenant_id, page_id) VALUES (:t, :p)"),
            {"t": TENANT, "p": ANCESTOR},
        )
    await sync_page(worker_engine)
    await dispatch(worker_engine)
    await run_index_jobs(worker_engine, provider)
    assert query(owner, "SELECT 1 FROM core.document_chunk") == [] and provider.calls == []
    assert not any("/blocks/" in call.url.path for call in server_under_ancestor.calls)


@pytest.mark.req("REQ-021")
async def test_req021_a_tenant_without_credentials_fails_the_job_with_the_class_and_keeps_chunks(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    server: CallRecorder,
) -> None:
    provider = FakeProvider()
    seed_connector(owner)
    await sync_page(worker_engine)
    await dispatch(worker_engine)
    await run_index_jobs(worker_engine, provider)
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM app.connector_credential"))
        conn.execute(text("DELETE FROM app.job"))
    await sync_page(worker_engine, "2026-12-01T09:00:00.000Z")
    await dispatch(worker_engine)
    await run_index_jobs(worker_engine, provider)
    failed = query(owner, "SELECT kind, last_error FROM app.job")
    assert ("index.update", "CredentialError") in failed
    assert query(owner, "SELECT content FROM core.document_chunk") == [("Notes.",)]


@pytest.mark.req("REQ-095")
async def test_req095_a_paused_source_makes_no_notion_request_and_the_job_does_not_fail(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    server: CallRecorder,
) -> None:
    provider = FakeProvider()
    seed_connector(owner)
    await sync_page(worker_engine)
    with owner.begin() as conn:
        conn.execute(text("UPDATE app.connector SET config = config || '{\"paused\": true}'"))
    await dispatch(worker_engine)
    jobs = await run_index_jobs(worker_engine, provider)
    assert len(jobs) == 1
    assert server.calls == [] and provider.calls == []
    assert query(owner, "SELECT 1 FROM core.document_chunk") == []
    # Ended as done: no error recorded, and nothing left to claim again.
    assert query(owner, "SELECT last_error FROM app.job WHERE kind = 'index.update'") == [(None,)]
    assert await run_index_jobs(worker_engine, provider) == []


CHUNKS = "SELECT content FROM core.document_chunk"


async def _indexed_then_paused(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    provider: FakeProvider,
) -> None:
    seed_connector(owner)
    await sync_page(worker_engine)
    await dispatch(worker_engine)
    await run_index_jobs(worker_engine, provider)
    assert query(owner, CHUNKS) == [("Notes.",)]
    with owner.begin() as conn:
        conn.execute(text("UPDATE app.connector SET config = config || '{\"paused\": true}'"))


async def _queue_event(engine: AsyncEngine, action: str) -> None:
    payload = {"source": SOURCE, "entity": "document", "entity_id": PAGE, "action": action}

    async def queue(session: AsyncSession) -> None:
        await enqueue(session, TENANT, KIND, "low", payload=payload, dedupe_key=f"t:{action}")

    await run_job(engine, TENANT, queue)


@pytest.mark.req("REQ-095")
async def test_req095_an_update_of_a_paused_source_keeps_the_stored_chunks(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    server: CallRecorder,
) -> None:
    provider = FakeProvider()
    await _indexed_then_paused(owner, worker_engine, provider)
    calls = len(server.calls)
    await _queue_event(worker_engine, "updated")
    assert len(await run_index_jobs(worker_engine, provider)) == 1
    assert len(server.calls) == calls
    assert query(owner, CHUNKS) == [("Notes.",)]


@pytest.mark.req("REQ-095")
@pytest.mark.req("REQ-077")
async def test_req095_req077_a_deleted_page_of_a_paused_source_loses_its_chunks_without_a_request(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    server: CallRecorder,
) -> None:
    provider = FakeProvider()
    await _indexed_then_paused(owner, worker_engine, provider)
    calls = len(server.calls)
    await _queue_event(worker_engine, "deleted")
    await run_index_jobs(worker_engine, provider)
    assert len(server.calls) == calls
    assert query(owner, CHUNKS) == []


@pytest.mark.req("REQ-095")
@pytest.mark.req("REQ-057")
async def test_req095_req057_an_excluded_page_of_a_paused_source_loses_its_chunks_without_a_request(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    server: CallRecorder,
) -> None:
    provider = FakeProvider()
    await _indexed_then_paused(owner, worker_engine, provider)
    with owner.begin() as conn:
        conn.execute(
            text("INSERT INTO app.excluded_page (tenant_id, page_id) VALUES (:t, :p)"),
            {"t": TENANT, "p": PAGE},
        )
    calls = len(server.calls)
    await _queue_event(worker_engine, "updated")
    await run_index_jobs(worker_engine, provider)
    assert len(server.calls) == calls
    assert query(owner, CHUNKS) == []
