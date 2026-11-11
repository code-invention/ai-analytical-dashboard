# AIAD-118: Create raw.record and core tables for deals, issues, sprints, documents, chunks, datasets and links with RLS

**Story:** AIAD-28 · **Requirement IDs:** REQ-016, REQ-021, REQ-066, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Migration of tables with personal data and free text. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-117
**Branch:** `feat/AIAD-118-core-tables-crm-issues-docs` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
`raw.record` (source, entity, source_id, payload JSONB, payload_hash, synced_at; unique (tenant, source, entity, source_id)) and `core.company`, `deal`, `issue`, `sprint`, `issue_status_change`, `document`, `document_chunk` (`vector(1536)`, `tsvector`, client/project/source/date tags, HNSW + GIN indexes), `dataset`, `dataset_row`, `source_ref`, `link_suggestion` exist with the standard policies.

## Context
- Files to change or add:
  - `backend/migrations/versions/0004_core_crm_issues_docs.py`
  - `backend/src/aiad/model/core.py`, `backend/src/aiad/model/raw.py`
  - `backend/tests/db/test_core2_policies.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-016`, `### REQ-021`, `### REQ-066`, `### REQ-077`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Same policy rules as the first core task, including review finding 1 (no `FOR ALL` worker policy).
- pgvector extension created by `aiad_owner`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given each new table, when the schema test runs, then it has `tenant_id NOT NULL` and `relforcerowsecurity = true` (REQ-016).
- [ ] Tests: Integration tests; names contain REQ-016, REQ-066. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-016")`, or `REQ-016` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run alembic upgrade head && uv run pytest -q tests/db/test_core2_policies.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-118 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
