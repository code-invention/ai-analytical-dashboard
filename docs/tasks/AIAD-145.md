# AIAD-145: Index TeamOS pages: chunk, embed and tag, with update and delete on change

**Story:** AIAD-33 · **Requirement IDs:** REQ-021, REQ-057, REQ-009 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Free text with personal data is sent to the AI provider. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-136, AIAD-144, AIAD-129, AIAD-103
**Branch:** `feat/AIAD-145-teamos-index-pipeline` off `development`
**ADRs:** ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
An outbox-driven job fetches in-scope page text, chunks it, embeds it with `AI_EMBEDDING_MODEL` (`text-embedding-3-small`) and stores `core.document_chunk` with embedding, `tsvector` and client, project, source and date tags; a changed page replaces its chunks; a deleted or excluded page has no chunks.

## Context
- Files to change or add:
  - `backend/src/aiad/knowledge/chunking.py`, `knowledge/index_job.py`
  - `backend/tests/knowledge/test_index.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-021`, `### REQ-057`, `### REQ-009`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Excluded pages (from AIAD-135, PR #100): the list is `app.excluded_page` (`tenant_id`, `page_id`). `page_id` is stored normalised: 32 lower-case hex characters, no dashes. Notion returns dashed UUIDs, so always compare IDs through `aiad.admin.excluded_pages.normalize_page_id`. The worker role (`aiad_worker`) can read the list of its own tenant only (SELECT, no write).
- The index job reads `app.excluded_page` when it runs: it does not fetch, chunk or embed an excluded page, and it deletes any existing chunks of it (REQ-057).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The first real embedding run waits for the OpenAI readiness item (AIAD-103).
- Re-embed runs on the low lane.
- Page text never goes to logs.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an excluded page, when the index job runs, then no chunk of it exists (REQ-021, REQ-057).
- [ ] Given a page that changed, when the next sync ends, then only the current chunks exist.
- [ ] Tests: Integration tests with a fake embedder; names contain REQ-021. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-021")`, or `REQ-021` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/knowledge/test_index.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-145 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
