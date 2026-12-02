"""Hybrid knowledge search: pgvector cosine and full text, merged by reciprocal rank fusion.

REQ-022, REQ-066 (ADR-003, ADR-006). The query runs as `aiad_ai` on `curated.v_knowledge_chunk`
inside the caller's tenant transaction, so the user's RLS settings decide which chunks exist for
it. Tenant, user and roles never come from the arguments. The caller embeds the query text.
"""

import math
import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

RRF_K = 60
CANDIDATES = 50
MAX_LIMIT = 50
EMBEDDING_DIM = 1536
_WORD = re.compile(r"\w+")

# Both rankings use the same filters; NULL means "no filter".
_FILTERS = (
    "(CAST(:client_id AS uuid) IS NULL OR client_id = CAST(:client_id AS uuid))"
    " AND (CAST(:source AS text) IS NULL OR source = :source)"
    " AND (CAST(:date_from AS date) IS NULL OR doc_date >= CAST(:date_from AS date))"
    " AND (CAST(:date_to AS date) IS NULL OR doc_date <= CAST(:date_to AS date))"
)
_SEARCH = text(
    f"""
WITH semantic AS (
  SELECT source, source_id, row_number() OVER (ORDER BY distance, source_id) AS rank
  FROM (
    -- Only a plain ORDER BY distance can use the HNSW index; the tiebreak is applied above it.
    SELECT source, source_id, distance FROM curated.v_knowledge_chunk
    WHERE distance IS NOT NULL AND {_FILTERS}
    ORDER BY distance LIMIT :candidates
  ) top
), keyword AS (
  SELECT source, source_id,
         row_number() OVER (ORDER BY ts_rank(tsv, q.query) DESC, source_id) AS rank
  FROM curated.v_knowledge_chunk, (SELECT to_tsquery('simple', :tsquery) AS query) q
  WHERE :tsquery <> '' AND tsv @@ q.query AND {_FILTERS}
  ORDER BY ts_rank(tsv, q.query) DESC, source_id LIMIT :candidates
), fused AS (
  SELECT coalesce(s.source, k.source) AS source, coalesce(s.source_id, k.source_id) AS source_id,
         coalesce(1.0 / (:rrf_k + s.rank), 0) + coalesce(1.0 / (:rrf_k + k.rank), 0) AS score
  FROM semantic s FULL JOIN keyword k USING (source, source_id)
)
SELECT v.content, v.source_url, v.doc_date, v.source, v.source_id, v.client_id, f.score
FROM fused f JOIN curated.v_knowledge_chunk v USING (source, source_id)
ORDER BY f.score DESC, v.source_id LIMIT :limit
"""  # noqa: S608
)


_SET_EMBEDDING = text("SELECT set_config('app.query_embedding', :embedding, true)")


@dataclass(frozen=True)
class KnowledgeFilters:
    client_id: str | None = None
    source: str | None = None
    date_from: date | None = None
    date_to: date | None = None


@dataclass(frozen=True)
class KnowledgeHit:
    text: str
    source_url: str | None
    doc_date: date | None
    source: str
    source_id: str
    client_id: str | None
    score: float


def _tsquery(query: str) -> str:
    # Any word may match (OR); ts_rank puts chunks with more words first. Words hold only
    # \w characters, so the string is a valid to_tsquery input.
    return " | ".join(dict.fromkeys(w.lower() for w in _WORD.findall(query)))


def _vector(values: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(v)) for v in values) + "]"


async def search(
    session: AsyncSession,
    query: str,
    embedding: Sequence[float],
    filters: KnowledgeFilters | None = None,
    limit: int = 10,
) -> list[KnowledgeHit]:
    """Return the best chunks for the query, as the `aiad_ai` role in the session's tenant."""
    if not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_LIMIT}")
    if len(embedding) != EMBEDDING_DIM or not all(math.isfinite(v) for v in embedding):
        raise ValueError(f"embedding must have {EMBEDDING_DIM} finite values")
    f = filters or KnowledgeFilters()
    if f.client_id is not None:
        try:
            client_id: str | None = str(uuid.UUID(str(f.client_id)))
        except ValueError:
            raise ValueError("client_id must be a UUID") from None
    else:
        client_id = None
    params: dict[str, Any] = {
        "embedding": _vector(embedding),
        "tsquery": _tsquery(query),
        "client_id": client_id,
        "source": f.source,
        "date_from": f.date_from,
        "date_to": f.date_to,
        "candidates": CANDIDATES,
        "rrf_k": RRF_K,
        "limit": limit,
    }
    # aiad_ai cannot call set_config or see the vector type, so the view reads the embedding
    # from a setting that is set before the role switch. Both end with the transaction.
    await session.execute(_SET_EMBEDDING, {"embedding": params.pop("embedding")})
    # The HNSW index spans all tenants and RLS filters after it. Iterative scan keeps reading the
    # index until enough rows of this tenant pass, in distance order; ef_search covers CANDIDATES.
    await session.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
    await session.execute(text(f"SET LOCAL hnsw.ef_search = {CANDIDATES}"))
    # The savepoint undoes the role switch if the query fails and the caller keeps the session.
    async with session.begin_nested():
        await session.execute(text("SET LOCAL ROLE aiad_ai"))
        rows = (await session.execute(_SEARCH, params)).mappings().all()
        await session.execute(text("RESET ROLE"))
    return [
        KnowledgeHit(
            r["content"],
            r["source_url"],
            r["doc_date"],
            r["source"],
            r["source_id"],
            str(r["client_id"]) if r["client_id"] else None,
            float(r["score"]),
        )
        for r in rows
    ]
