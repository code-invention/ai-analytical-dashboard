# Knowledge index

The knowledge index holds text chunks of TeamOS pages. The AI agent searches it with the tool `search_knowledge`. This page describes the index on development.

- **Design:** `docs/architecture.md`, sections 3.1, 5 and 6. ADR-003 holds the storage design. ADR-006 holds the agent design.
- **Code:** `backend/src/aiad/knowledge/` (`chunking.py`, `index_job.py`, `search.py`).
- **Tables and views:** `docs/technical/data-model.md`.

## 1. Scope

| Item | Value |
| --- | --- |
| Source | TeamOS (Notion), source `notion` |
| Content | Page text of shared, non-excluded pages (REQ-021) |
| Not indexed | Excluded pages (REQ-057). Jira text (REQ-023, Could) is not built. |
| Embedding model | `AI_EMBEDDING_MODEL`, expected `text-embedding-3-small` (1536 dimensions, ADR-005) |
| Provider | OpenAI EU endpoint `https://eu.api.openai.com/v1` (ADR-005 amendment, 2026-11-16) |

## 2. Pipeline

1. A TeamOS page changes. The sync writes a `document` event to `app.outbox_event`.
2. The outbox dispatcher routes the event to the `index.update` job (high lane, see `connectors.md`).
3. The job checks that the source is not paused. A paused source makes no request to read the page (REQ-095). A deleted or excluded page still loses its chunks.
4. The job reads the page text live through the TeamOS connector (`live_lookup`). AIAD does not store a copy of the text. The job takes the tags (document ID, client, project, edit date) from `core.document`. It splits the text into chunks.
5. The job embeds the chunks in batches of 64 with `AI_EMBEDDING_MODEL`.
6. The job replaces the chunks of the page in one transaction. A failed embedding keeps the old chunks.

**Chunking** (`backend/src/aiad/knowledge/chunking.py`):

| Parameter | Value |
| --- | --- |
| Maximum chunk size | 1500 characters |
| Overlap between chunks | 150 characters |
| Packing | Paragraphs are packed up to the maximum. A longer paragraph is cut at a space. |

**Re-embed.** A re-embed job (low lane) queues the whole tenant again (`enqueue_reindex` in `index_job.py`). Use it after a change of the embedding model. Changing the model re-embeds the whole index.

## 3. Storage

| Object | Holds | Index |
| --- | --- | --- |
| `core.document` | Page metadata: title, source ID, client and project links, edit date. | btree on (tenant, client) and (tenant, project) |
| `core.document_chunk` | One chunk: source, source ID (`<page>:<index>`), document ID, chunk index, content, `embedding vector(1536)`, `tsv` tsvector | HNSW (cosine) on `embedding`; GIN on `tsv` |
| `curated.v_knowledge_chunk` | The view that the agent reads. | Through the base table |

The full-text column `tsv` is generated with the `simple` configuration. Migrations 0004 and 0022 create these objects.

Row-level security applies to `core.document_chunk`. A user sees only the chunks of the active tenant. The agent reads the chunks through `curated.v_knowledge_chunk` as the `aiad_ai` role, inside the tenant transaction of the Management user.

## 4. Search

`search()` in `backend/src/aiad/knowledge/search.py` runs one hybrid query:

1. **Vector ranking:** pgvector cosine distance on `embedding`.
2. **Text ranking:** `ts_rank` on `tsv`. The query words become a `tsquery`.
3. **Fusion:** both rankings merge by reciprocal rank fusion with k = 60.

| Parameter | Value |
| --- | --- |
| Candidates per ranking | 50 |
| Maximum result limit | 50 |
| Query embedding | 1536 finite numbers. Any other shape raises an error. |
| Filters | Client, source, date. A NULL filter means no filter. |

The query runs as role `aiad_ai` on `curated.v_knowledge_chunk`. It runs in the caller's tenant transaction, so the user's row-level security settings decide which chunks the query sees. The tenant, the user and the roles never come from the arguments (REQ-066).

The caller embeds the query text. The embedding passes to the query through the session setting `app.query_embedding`.

## 5. Agent use

The agent tool `search_knowledge` calls `search()`. The answer shows the source and its freshness (REQ-036). Chunk text sits inside a data block. Chunk text never changes the tool set or the scope (REQ-069).

## 6. Cost and limits

| Item | Value | Source |
| --- | --- | --- |
| One-time index backfill per tenant | USD 0.20 to 1.30 | `architecture.md`, section 15.2 |
| Ongoing embedding per month | About 1 to 2 million tokens per tenant | `architecture.md`, section 15.2 |

## 7. Privacy

- Page text may name client contacts. The index holds that text (`architecture.md`, section 9, TeamOS rows).
- The embedding input goes to the OpenAI EU endpoint. The calls use `store=false` (ADR-005).
- The log line `teamos_page_indexed` holds the tenant ID, the chunk count and a truncation flag. It holds no page text.
- A deleted page or an excluded page loses its chunks at once. The `index.update` job deletes them on a `deleted` event, or when the page is excluded at the time the job runs.
- Adding an excluded page queues a reconcile job at once (`backend/src/aiad/admin/excluded_pages.py`). The reconcile removes the data already stored for the page.
- The nightly reconcile is the backstop (REQ-009, REQ-057).
