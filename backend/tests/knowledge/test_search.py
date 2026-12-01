"""Hybrid knowledge search with fixed synthetic embeddings (REQ-022, REQ-066)."""

import random
from collections.abc import AsyncIterator, Iterator
from datetime import date

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.knowledge import search as search_module
from aiad.knowledge.search import KnowledgeFilters, search
from aiad.tenancy.context import TenantContext, tenant_session
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, role_url

pytestmark = pytest.mark.integration

DIM = 1536
CLIENT_A, CLIENT_B = (f"00000000-0000-0000-0000-{n:012d}" for n in (1, 2))
QUERY_VEC = [1.0] + [0.0] * (DIM - 1)


def vec(w0: float, axis: int = 5, w: float = 0.0) -> str:
    """Weight w0 on the query axis and w on another axis: a fixed cosine distance to QUERY_VEC."""
    values = [0.0] * DIM
    values[0] = w0
    values[axis] = w
    return "[" + ",".join(map(str, values)) + "]"


# source_id, content, embedding, client, source, doc_date. Cosine distance to the query:
# m 0.005, j 0.713, f 0.900, k 1.000. Only k and j contain the word "zebrafish" (k twice).
# Expected fusion order for "zebrafish": j (keyword 2, meaning 2), k (keyword 1, meaning 4),
# m (meaning 1 only), f (meaning 3 only).
CHUNKS = (
    (
        "k:0",
        "The zebrafish review: zebrafish mentions invoices.",  # keyword-only: no meaning match
        vec(0.0, 3, 1.0),
        CLIENT_A,
        "notion",
        "2026-01-10",
    ),
    (
        "m:0",
        "Planning notes about the onboarding of new staff.",  # meaning-only: no keyword
        vec(1.0, 5, 0.1),
        CLIENT_A,
        "notion",
        "2026-02-10",
    ),
    (
        "f:0",
        "Unrelated lunch menu for the office.",
        vec(0.1, 7, 1.0),
        CLIENT_B,
        "notion",
        "2026-03-10",
    ),
    (
        "j:0",
        "Issue text with zebrafish in the title.",
        vec(0.3, 8, 1.0),
        CLIENT_B,
        "jira",
        "2026-04-10",
    ),
)
_CLIENT = (
    "INSERT INTO core.client (id, tenant_id, source, source_id, name)"
    " VALUES (:id, :t, 'notion', :sid, 'Synthetic Client')"
)
_DOC = (
    "INSERT INTO core.document (tenant_id, source, source_id, title, url)"
    " VALUES (:t, :src, :sid, 'Synthetic', :url)"
)
_CHUNK = (
    "INSERT INTO core.document_chunk (tenant_id, source, source_id, document_id, chunk_index,"
    " content, embedding, client_id, doc_date) VALUES (:t, :src, :sid,"
    " (SELECT id FROM core.document WHERE tenant_id = :t AND source = :src AND source_id = :sid),"
    " 0, :c, CAST(:e AS vector), :cl, :d)"
)
_OTHER_CHUNK = (
    "INSERT INTO core.document_chunk (tenant_id, source, source_id, chunk_index, content,"
    " embedding, doc_date) VALUES (:t, 'notion', 'x:0', 0,"
    " 'zebrafish onboarding of another tenant', CAST(:e AS vector), '2026-01-01')"
)


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    engine = create_engine(migrated_url)

    def clean() -> None:
        with engine.begin() as conn:
            for table in ("core.document_chunk", "core.document", "core.client"):
                conn.execute(text(f"DELETE FROM {table}"))  # noqa: S608

    clean()
    with engine.begin() as conn:
        for client in (CLIENT_A, CLIENT_B):
            conn.execute(text(_CLIENT), {"id": client, "t": TENANT, "sid": client[-2:]})
        for sid, content, embedding, client, source, day in CHUNKS:
            conn.execute(
                text(_DOC),
                {"t": TENANT, "src": source, "sid": sid, "url": f"https://example.test/{sid}"},
            )
            conn.execute(
                text(_CHUNK),
                {
                    "t": TENANT,
                    "src": source,
                    "sid": sid,
                    "c": content,
                    "e": embedding,
                    "cl": client,
                    "d": day,
                },
            )
        # The other tenant holds a chunk that matches the query by words and by meaning.
        conn.execute(text(_OTHER_CHUNK), {"t": OTHER_TENANT, "e": vec(1.0)})
    yield engine
    clean()
    engine.dispose()


@pytest.fixture
async def superuser(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(migrated_url)
    yield engine
    await engine.dispose()


@pytest.fixture
async def app(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_app"), pool_size=2)
    yield engine
    await engine.dispose()


async def run(
    app: AsyncEngine,
    filters: KnowledgeFilters | None = None,
    tenant: str = TENANT,
    query: str = "zebrafish",
    limit: int = 10,
    roles: tuple[str, ...] = ("management",),
) -> list[str]:
    async with tenant_session(app, TenantContext(tenant, "u1", roles)) as session:
        hits = await search(session, query, QUERY_VEC, filters, limit)
    return [h.source_id for h in hits]


@pytest.mark.req("REQ-022")
async def test_req022_keyword_only_and_meaning_only_matches_both_rank_in_top_results(
    owner: Engine, app: AsyncEngine
) -> None:
    # k matches by keyword only, m by meaning only; both come before the filler f.
    assert await run(app) == ["j:0", "k:0", "m:0", "f:0"]


@pytest.mark.req("REQ-022")
async def test_req022_hit_has_text_source_link_and_date(owner: Engine, app: AsyncEngine) -> None:
    async with tenant_session(app, TenantContext(TENANT, "u1", ("management",))) as session:
        [hit] = await search(session, "zebrafish", QUERY_VEC, limit=1)
    assert hit.source_id == "j:0"
    assert hit.text == "Issue text with zebrafish in the title."
    assert hit.source_url == "https://example.test/j:0"
    assert hit.doc_date == date(2026, 4, 10)


@pytest.mark.req("REQ-022")
async def test_req022_filters_return_only_matching_chunks(owner: Engine, app: AsyncEngine) -> None:
    assert set(await run(app, KnowledgeFilters(client_id=CLIENT_B))) == {"f:0", "j:0"}
    assert set(await run(app, KnowledgeFilters(source="jira"))) == {"j:0"}
    window = KnowledgeFilters(date_from=date(2026, 2, 1), date_to=date(2026, 3, 31))
    assert set(await run(app, window)) == {"m:0", "f:0"}
    assert await run(app, KnowledgeFilters(client_id=CLIENT_A, source="jira")) == []


@pytest.mark.req("REQ-022")
async def test_req022_query_without_words_falls_back_to_meaning_and_limit_is_checked(
    owner: Engine, app: AsyncEngine
) -> None:
    assert await run(app, query="?!", limit=1) == ["m:0"]
    with pytest.raises(ValueError, match="limit"):
        await run(app, limit=0)


@pytest.mark.req("REQ-022")
@pytest.mark.req("REQ-066")
async def test_req022_req066_no_chunk_of_another_tenant_returns(
    owner: Engine, app: AsyncEngine
) -> None:
    assert "x:0" not in await run(app)
    assert await run(app, tenant="futurebrains") == []
    assert await run(app, tenant=OTHER_TENANT) == ["x:0"]


@pytest.mark.req("REQ-066")
async def test_req066_search_without_management_role_returns_nothing(
    owner: Engine, app: AsyncEngine
) -> None:
    assert await run(app, roles=()) == []


# 400 chunks of two other tenants, all closer to the query (cosine distance about 0.1) than the
# searching tenant's far:0 (0.257). Each has its own random direction, like real embeddings, so the
# HNSW graph stays connected: near-identical vectors make a graph that cannot reach far:0.
_CROWD = (
    "INSERT INTO core.document_chunk (tenant_id, source, source_id, chunk_index, content,"
    " embedding, doc_date) VALUES (:t, 'notion', :sid, 0, 'crowd chunk', CAST(:e AS vector),"
    " '2026-01-01')"
)


_FAR = (
    "INSERT INTO core.document_chunk (tenant_id, source, source_id, chunk_index, content,"
    " embedding, doc_date) VALUES (:t, 'notion', 'far:0', 0, 'distant meaning match',"
    " CAST(:e AS vector), '2026-01-01')"
)


def crowd_vec(rng: random.Random) -> str:
    values = [rng.gauss(0, 0.012) for _ in range(DIM)]
    values[0] += 1.0
    return "[" + ",".join(map(str, values)) + "]"


class _Rollback(Exception):
    pass


@pytest.mark.req("REQ-022")
@pytest.mark.req("REQ-066")
async def test_req022_req066_meaning_match_survives_closer_chunks_of_other_tenants(
    owner: Engine, superuser: AsyncEngine
) -> None:
    with owner.begin() as conn:
        rng = random.Random(158)  # noqa: S311 - fixed synthetic data
        rows = [
            {"t": tenant, "sid": f"crowd:{n}", "e": crowd_vec(rng)}
            for tenant in (OTHER_TENANT, "futurebrains")
            for n in range(200)
        ]
        conn.execute(text(_CROWD), rows)
        conn.execute(text(_FAR), {"t": TENANT, "e": vec(1.0, 5, 0.9)})
        conn.execute(text("ANALYZE core.document_chunk"))
    context = TenantContext(TENANT, "u1", ("management",))
    ids: list[str] = []
    used_hnsw = False
    with pytest.raises(_Rollback):
        async with tenant_session(superuser, context) as session:
            # The planner prefers the tenant B-tree on this small table. Drop those indexes in a
            # transaction that is rolled back, so the HNSW index is the only way to order by
            # distance, as on real data volume.
            for index in ("client", "document", "project"):
                await session.execute(text(f"DROP INDEX core.document_chunk_{index}_idx"))
            await session.execute(
                text(
                    "ALTER TABLE core.document_chunk"
                    " DROP CONSTRAINT document_chunk_tenant_id_source_source_id_key"
                )
            )
            # REINDEX builds the index from the current rows only, without earlier dead entries.
            await session.execute(text("REINDEX INDEX core.document_chunk_embedding_idx"))
            await session.execute(text("SET LOCAL enable_seqscan = off"))
            plan = await session.execute(
                text(
                    "EXPLAIN SELECT source_id FROM core.document_chunk"
                    " ORDER BY embedding <=> CAST(:e AS vector) LIMIT 50"
                ),
                {"e": "[" + ",".join(map(str, QUERY_VEC)) + "]"},
            )
            used_hnsw = any("document_chunk_embedding_idx" in r[0] for r in plan)
            await session.execute(text("SET LOCAL ROLE aiad_app"))
            ids = [h.source_id for h in await search(session, "?!", QUERY_VEC, limit=3)]
            raise _Rollback
    assert used_hnsw
    # m:0 (0.005) is nearer than the crowd; far:0 lies behind all 400 chunks of other tenants.
    assert ids[:2] == ["m:0", "far:0"]


@pytest.mark.req("REQ-022")
async def test_req022_bad_embedding_or_client_id_is_rejected_before_any_sql(
    owner: Engine, app: AsyncEngine
) -> None:
    async with tenant_session(app, TenantContext(TENANT, "u1", ("management",))) as session:
        with pytest.raises(ValueError, match="embedding"):
            await search(session, "zebrafish", [1.0, 0.0])
        with pytest.raises(ValueError, match="embedding"):
            await search(session, "zebrafish", [float("nan")] + [0.0] * (DIM - 1))
        with pytest.raises(ValueError, match="embedding"):
            await search(session, "zebrafish", [float("inf")] + [0.0] * (DIM - 1))
        with pytest.raises(ValueError, match="client_id"):
            await search(session, "zebrafish", QUERY_VEC, KnowledgeFilters(client_id="x' OR 1=1"))
        assert (await session.execute(text("SELECT current_user"))).scalar_one() == "aiad_app"


@pytest.mark.req("REQ-066")
async def test_req066_session_is_not_left_as_aiad_ai_after_a_failed_query(
    owner: Engine, app: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(search_module, "_SEARCH", text("SELECT 1 / 0"))
    async with tenant_session(app, TenantContext(TENANT, "u1", ("management",))) as session:
        with pytest.raises(DBAPIError):
            await search(session, "zebrafish", QUERY_VEC)
        assert (await session.execute(text("SELECT current_user"))).scalar_one() == "aiad_app"
