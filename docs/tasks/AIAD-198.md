# AIAD-198: Replace datasets on re-upload and use them in widgets and the query_dataset tool

**Story:** AIAD-60 · **Requirement IDs:** REQ-048, REQ-049 · **Labels:** backend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:high — Data migration (a new revision `v_dataset_rows`) on tenant-scoped data with row-level security. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-197, AIAD-147, AIAD-161
**Branch:** `feat/AIAD-198-dataset-replace-query-tool` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`), ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)

## Goal
A confirmed mapping for an existing dataset replaces all its rows in one transaction; `curated.v_dataset_rows` exposes mapped rows; `GET /api/datasets` lists them; the query compiler accepts `query.dataset`; the agent tool `query_dataset` reads them and reports dataset name and upload date as freshness.

## Context
- Files to change or add:
  - `backend/src/aiad/uploads/datasets.py`, `backend/src/aiad/agent/tools/query_dataset.py`, compiler change
  - `backend/migrations/versions/<NNNN>_v_dataset_rows.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
  - `backend/tests/uploads/test_datasets.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-048`, `### REQ-049`).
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
- [ ] Given a re-upload with a confirmed mapping, when queried, then only new rows return (REQ-048).
- [ ] Given a mapped dataset, when the AI answers from it, then the sources show dataset name and upload date (REQ-049).
- [ ] Tests: Integration tests; names contain REQ-048, REQ-049. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-048")`, or `REQ-048` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/uploads/test_datasets.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-198 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
