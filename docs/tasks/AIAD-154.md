# AIAD-154: Reconcile deleted, deselected and excluded records nightly across raw, core, aggregates and index

**Story:** AIAD-21 · **Requirement IDs:** REQ-009, REQ-075, REQ-057, REQ-010 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Deletes personal data. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-138, AIAD-270 (use its `make_open_connector` for the `sync.reconcile` handler), AIAD-145, AIAD-134, AIAD-136
**Scope note (MOCO scope, Management 2026-11-30):** MOCO `reconcile()` returns IDs only for the areas that are on (AIAD-266). Treat a missing entity key as "not reconciled", never as "all deleted". Switching a MOCO area off stops the fetch and deletes nothing: the reconciliation does not touch the records of an off area that AIAD stored earlier (OQ-47b, decided, Tech Lead 2026-11-30; the project needs all MOCO data later). Add a test: stored records of an off MOCO area stay after the reconciliation.
**Branch:** `feat/AIAD-154-nightly-reconciliation` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
At `RECONCILE_CRON` (02:00 Europe/Berlin) each connector's `reconcile()` lists source IDs; the core deletes missing records, deselected Jira projects and excluded TeamOS pages from `raw`, `core`, the curated aggregates and `core.document_chunk`, and logs counts in `app.sync_run`.

## Context
- Files to change or add:
  - `backend/src/aiad/sync/reconcile.py`, connector `reconcile()` methods
  - `backend/tests/sync/test_reconcile.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-009`, `### REQ-075`, `### REQ-057`, `### REQ-010`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Excluded pages (from AIAD-135, PR #100): the list is `app.excluded_page` (`tenant_id`, `page_id`). `page_id` is stored normalised: 32 lower-case hex characters, no dashes. Notion returns dashed UUIDs, so always compare IDs through `aiad.admin.excluded_pages.normalize_page_id`. The worker role (`aiad_worker`) can read the list of its own tenant only (SELECT, no write).
- Read `app.excluded_page` at purge time, not when the job is queued. Reason: adding a page queues `sync.reconcile` (lane `high`, source `notion`, dedupe key `reconcile:notion`), but the dedupe key also counts a `running` job. So a page added while a reconcile runs queues no new job. If the running job read the list at its start, the page's data stays until the next night (AIAD-135 review, PR #100).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a record deleted in the source, when reconciliation runs, then it is gone from `raw`, `core`, aggregates and the index (REQ-009).
- [ ] Given a deselected Jira project or an excluded page, when reconciliation runs, then all its stored and indexed data is gone (REQ-010, REQ-057).
- [ ] Tests: Integration tests; names contain REQ-009, REQ-075. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-009")`, or `REQ-009` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] Given a page is added to `app.excluded_page` while a reconcile job runs, when that job purges, then the page's data is gone (REQ-057).
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_reconcile.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-154 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
