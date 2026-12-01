# AIAD-276: Wire the outbox and the index.update handler so TeamOS pages are indexed from real syncs

**Story:** AIAD-20 · **Requirement IDs:** REQ-021, REQ-057, REQ-011, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 2 (after AIAD-274 Part A)
**Risk:** risk:high — Sends the text of real TeamOS pages (personal data possible) to the AI provider and adds production worker config (a new job handler and the outbox dispatch). The PR merges only after the Tech Lead approves it on the code host (on GitHub Free, ADR-014: the Tech Lead's merge is the approval).
**Depends on:** AIAD-274 Part A (writes `core.document` in the TeamOS `after_page` hook), AIAD-270 (`open_connector`, `sync/hooks.py`; done), AIAD-145 (`index.update` handler; done), AIAD-129 (outbox and dispatcher; done)
**Blocks:** AIAD-157 (its `link.suggest` route uses the route filter of this task), AIAD-186 (the never-store scan of the index needs an index filled by a sync), AIAD-226 (Jira text index adds a route and a source to this wiring)
**Branch:** `feat/AIAD-276-outbox-index-wiring` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Why
Gap found in the AIAD-270 reviews. The index job of AIAD-145 (`knowledge/index_job.py`) works, but it never runs on real data:
1. No code calls `sync/outbox.publish()`, so no event exists.
2. The worker (`backend/src/aiad/worker.py`, `build_registry`) registers no `index.update` handler.
3. `build_scheduler` (`sync/scheduler.py`) starts the outbox dispatch only when every kind in `ROUTES` has a handler. `ROUTES` holds `index.update`, `aggregate.refresh`, `people.match` and `link.suggest`. No handler exists for `link.suggest` (AIAD-157 is not built), so the dispatch never starts.
4. The dispatcher sends every event to every route. One document event would queue one `people.match` and one full `aggregate.refresh` per page. AIAD-270 already queues `people.match` once per tenant at run end (`sync/hooks.py`, `finish_run`), which replaces the outbox route (AIAD-139 log, 2026-11-30).
5. `make_index_handler(provider, fetch)` takes one `fetch(page_id)` for all tenants. The page text must come from the job tenant's TeamOS credentials.

Also, the aggregates (`curated.agg_hours_daily`) refresh today only after `people.match` merges persons. The outbox route `aggregate.refresh` was the intended trigger after a sync (AIAD-140 log, 2026-11-25, follow-up 1). This task removes that route, so it adds the run-end trigger.

## Goal
A TeamOS sync that inserts or changes a `core.document` row publishes one outbox event in the same transaction. The dispatcher runs and routes the event only to `index.update`. The worker handles it with the AI provider and the tenant's TeamOS connector, and the page's chunks are in `core.document_chunk`. A finished MOCO run queues one `aggregate.refresh` for the tenant.

## Context
- Files to change or add:
  - `backend/src/aiad/sync/outbox.py`: add a filter to `Route` and use it in `_dispatch_tenant`; change `ROUTES` (Design 2).
  - `backend/src/aiad/connectors/teamos/core_mapping.py` (added by AIAD-274 Part A): publish the event for an inserted or changed document (Design 1).
  - `backend/src/aiad/knowledge/index_job.py`: per-tenant fetcher (Design 3).
  - `backend/src/aiad/worker.py`: register `index.update` in `build_registry` (Design 4).
  - `backend/src/aiad/sync/hooks.py`: queue `aggregate.refresh` at the end of a MOCO run (Design 5).
  - `docs/architecture.md` §5 "Outbox" line: name the routes as built (one line).
  - Tests: `backend/tests/sync/test_outbox.py`, `backend/tests/knowledge/test_index.py`, `backend/tests/sync/test_worker.py`, `backend/tests/connectors/teamos/test_core_mapping.py`, and one new end-to-end test (Done when).
- Existing interfaces to use (do not rebuild them):
  - `Event(event_id, tenant_id, source, entity, entity_id, action, occurred_at)` and `publish(session, event) -> bool` (`sync/outbox.py`). `publish` needs the tenant context on the session (RLS). Duplicate `event_id`s are ignored.
  - `dispatch(engine, routes)`, `Route(kind, lane)`, `ROUTES` (`sync/outbox.py`); `build_scheduler(engine, registry, schedules)` (`sync/scheduler.py`): it adds the dispatch job only when every kind in `ROUTES` is in the registry. Keep that rule: an event is marked dispatched once, so a missing handler must not drop its job.
  - `make_index_handler(provider, fetch)`, `index_page(...)`, `KIND = "index.update"`, `PageFetcher = Callable[[str], Awaitable[Mapping[str, Any]]]` (`knowledge/index_job.py`). The handler ignores events that are not `source = "notion"` and `entity = "document"`. It reads `app.excluded_page` when the job runs.
  - `make_open_connector(engine, settings) -> OpenConnector` (`sync/factories.py`): `open_connector(tenant_id, "notion")` is an async context manager that yields the tenant's `TeamosConnector` with the shared per-tenant `RequestBudget` (REQ-011).
  - `TeamosConnector.live_lookup("page", page_id)` (`connectors/teamos/connector.py`): returns `{}` for an excluded page, a page with an excluded ancestor, a trashed page or a page that is not shared. The index must use it (comment above `PageFetcher`, REQ-057).
  - `build_provider(settings) -> ModelProvider` (`ai_provider/__init__.py`). The worker container already gets the AI variables (`*ai` in `deploy/compose.yaml`).
  - `SOURCE = "notion"` (`aiad.admin.excluded_pages`, same value as the connector).
  - `enqueue(session, tenant_id, kind, lane, payload=..., dedupe_key=...)` (`sync/queue.py`); the dedupe key is unique among `queued` and `running` jobs.
- Requirement text: `docs/requirements.md` (`### REQ-021`, `### REQ-057`, `### REQ-011`, `### REQ-077`). Design: `docs/architecture.md` §5 (queue, outbox), §6 (index), cost section (index backfill per tenant USD 0.20 to 1.30).
- Brief of the TeamOS core mapping: `docs/tasks/AIAD-274.md` (Part A).
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Design
1. **Publish.** In the TeamOS `after_page` mapper, the `core.document` upsert returns the row only when it is new or when `last_edited_at` changed (for example `ON CONFLICT ... DO UPDATE ... WHERE core.document.last_edited_at IS DISTINCT FROM excluded.last_edited_at RETURNING id`). For each returned row, publish `Event(source="notion", entity="document", entity_id=<page id>, action="created"|"updated")` in the same transaction. Use a deterministic `event_id`: `uuid5` of tenant, page ID and `last_edited_at`. A re-run of the same page then publishes nothing new, and nothing is embedded again (cost). Deletes are not published here (AIAD-154 deletes chunks).
2. **Routes.** Give `Route` an optional filter on `source` and `entity` (`None` = all). `_dispatch_tenant` enqueues an event only to the routes that match it. `ROUTES` becomes `(Route("index.update", "high", sources={"notion"}, entities={"document"}),)`. Remove `people.match` (run-end trigger since AIAD-270), `aggregate.refresh` (Design 5) and `link.suggest` (AIAD-157 adds its route together with its handler). The "all routes or none" rule in `build_scheduler` stays, and now the dispatch starts.
3. **Per-tenant fetcher.** Change `make_index_handler(provider, fetch)` to `make_index_handler(provider, open_fetch)`, where `open_fetch(tenant_id)` is an async context manager that yields a `PageFetcher`. The worker builds `open_fetch` from `open_connector(tenant_id, "notion")` and `connector.live_lookup("page", page_id)`. Open the fetcher only when the page is not deleted and not excluded (the handler checks these first today). A connector setup failure (no TeamOS credentials, bad config) fails the job with the error class only; the old chunks stay, because the delete and the insert share one transaction.
4. **Worker.** In `build_registry`, build the provider once with `build_provider(settings)` and register `KIND: make_index_handler(provider, open_fetch)`. Fail fast: if the AI settings are not valid, the worker does not start (Tech Lead decision, 2026-12-01: accepted; the handler is not optional). Check that `deploy/.env.example` lists every AI variable that the worker needs; if one is missing, add it.
5. **Aggregates.** In `finish_run`, for `source == "moco"`, enqueue `aggregate.refresh` on the high lane with the dedupe key `aggregate.refresh:<tenant_id>`, in the same transaction as the `people.match` enqueue.

## Constraints
- No migration, no new dependency, no new environment variable (unless Design 4 shows one is missing from `deploy/.env.example`).
- Page text and document titles never appear in logs or job payloads: a job carries IDs only (REQ-077, outbox docstring). Log the tenant ID, counts and error classes only.
- The index never holds a chunk of an excluded page or of a page under an excluded ancestor (REQ-057).
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078). Tests use a fake embedder and a fake Notion server or the call recorder, never a real source or a real AI provider.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows, split: (1) route filter, publish and aggregate trigger; (2) per-tenant fetcher and worker registration. Tell the Orchestrator.
- Stack per ADR-001.

## Out of scope
- Mapping TeamOS records into `core` (AIAD-274 Part A).
- Deleted or excluded pages at night (AIAD-154). Re-embed of all pages (`enqueue_reindex` exists).
- The `link.suggest` route and handler (AIAD-157). Jira text in the index (AIAD-226).
- Events for MOCO, Jira or HubSpot records.
- AI token metering of embeddings. If no task covers it, add a comment on this item.

## Done when
- [ ] Given a synthetic TeamOS sync page with a new document, when the page is written, then one `app.outbox_event` row exists in the same transaction; after `dispatch()` and the worker run, `core.document_chunk` holds the page's chunks with the document's client, project and date tags (REQ-021).
- [ ] Given the same page with the same `last_edited` in a second sync, when it is written, then no new event is published and the fake embedder gets no call.
- [ ] Given a document event of a page on the excluded list or under an excluded ancestor, when the job runs, then the page has no chunks and the fake Notion server gets no request for its blocks (REQ-057).
- [ ] Given events of other sources or entities, when `dispatch()` runs, then no `index.update` job is queued for them.
- [ ] Given `build_registry(engine, settings)` with valid AI settings, when `build_scheduler` runs, then the `outbox.dispatch` job is scheduled.
- [ ] Given a tenant with no TeamOS credentials, when an `index.update` job runs, then it fails with the error class only and the earlier chunks stay.
- [ ] Given a successful MOCO run, when it ends, then one `aggregate.refresh` job is queued for the tenant; a second run before it starts queues no duplicate.
- [ ] Tests: integration tests with the database, a fake embedder and a fake Notion server; marks carry the requirement IDs (`@pytest.mark.req("REQ-021")`, `REQ-057`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync tests/knowledge tests/connectors/teamos`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-276 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
