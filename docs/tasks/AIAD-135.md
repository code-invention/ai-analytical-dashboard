# AIAD-135: Add app.excluded_page and the Admin excluded-pages API with the initial list per tenant

**Story:** AIAD-69 · **Requirement IDs:** REQ-057, REQ-005, REQ-021 · **Labels:** backend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Controls which sensitive (HR) pages enter AIAD. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-125, AIAD-127, AIAD-128 (job queue table `app.job` and the queue API; adding a page enqueues a reconciliation job)
**Branch:** `feat/AIAD-135-excluded-pages-api` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
`GET/POST /api/admin/teamos/excluded-pages` and `DELETE …/{pageId}` maintain `app.excluded_page` per tenant; adding a page enqueues a reconciliation job for it; `aiad excluded-pages import <tenant> <file>` loads the initial HR list that management names (OQ-21).

## Context
- Files to change or add:
  - `backend/src/aiad/admin/excluded_pages.py`
  - `backend/migrations/versions/0010_excluded_page.py`
  - `backend/tests/admin/test_excluded_pages.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-057`, `### REQ-005`, `### REQ-021`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise). Expected order on `development`: 0010 (AIAD-128 PR-A, job queue), 0011 (AIAD-131); this migration takes the next free number after 0011 (0012 or later).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an Admin adds a page, when it is saved, then the TeamOS connector and the index skip it from the next run and a reconcile job is queued (REQ-057).
- [ ] Given a new tenant, when it is set up with the import command, then the list holds the named HR pages.
- [ ] Tests: Integration tests; names contain REQ-057. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-057")`, or `REQ-057` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_excluded_pages.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-135 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
