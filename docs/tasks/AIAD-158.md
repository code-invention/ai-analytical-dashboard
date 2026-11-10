# AIAD-158: Build hybrid knowledge search on v_knowledge_chunk with filters

**Story:** AIAD-34 · **Requirement IDs:** REQ-022, REQ-066 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Data migration (`0016_v_knowledge_chunk`) on tenant-scoped data with row-level security. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-145
**Branch:** `feat/AIAD-158-hybrid-knowledge-search` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)

## Goal
`curated.v_knowledge_chunk` and `knowledge.search(query, filters)` combine pgvector cosine and `ts_rank` full text by reciprocal rank fusion, filter by client, source and date, and return chunk text, source link and date, under the `aiad_ai` role and the user's RLS settings.

## Context
- Files to change or add:
  - `backend/migrations/versions/0016_v_knowledge_chunk.py`
  - `backend/src/aiad/knowledge/search.py`
  - `backend/tests/knowledge/test_search.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-022`, `### REQ-066`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a keyword-only match and a meaning-only match, when searched, then both appear in the top results (REQ-022).
- [ ] Given filters, when searched, then only matching chunks return.
- [ ] Given a user of tenant A, when searched, then no chunk of tenant B returns.
- [ ] Tests: Integration tests with fixed synthetic embeddings; names contain REQ-022. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-022")`, or `REQ-022` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/knowledge/test_search.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-158 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
