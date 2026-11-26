# AIAD-136: Sync the TeamOS projects database and client page properties, skipping excluded pages

**Story:** AIAD-17 · **Requirement IDs:** REQ-005, REQ-057, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Free text that may hold personal data. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-130, AIAD-118, AIAD-135
**Branch:** `feat/AIAD-136-teamos-connector` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
The TeamOS (Notion) connector stores the projects database (name, client, status, team and roles) and client page properties for pages shared with the integration, and `core.document` metadata for the index; excluded pages are skipped before any write.

## Context
- Files to change or add:
  - `backend/src/aiad/connectors/teamos/connector.py`, `teamos/mapping.py`
  - `backend/tests/connectors/teamos/test_teamos.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-005`, `### REQ-057`, `### REQ-077`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Excluded pages (from AIAD-135, PR #100): the list is `app.excluded_page` (`tenant_id`, `page_id`). `page_id` is stored normalised: 32 lower-case hex characters, no dashes. Notion returns dashed UUIDs, so always compare IDs through `aiad.admin.excluded_pages.normalize_page_id`. The worker role (`aiad_worker`) can read the list of its own tenant only (SELECT, no write).
- Skip an excluded page before any write to `raw`, `core` or `core.document`, and before the page is handed to the index (REQ-057).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Tech Lead decision (2026-11-26): the code and tests use synthetic fixtures only, so this task does not wait for AIAD-102. The first real sync on Dev needs the AIAD-102 credentials.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an excluded page, when the sync runs, then nothing from it is stored (REQ-005, REQ-057).
- [ ] Given a page not shared with the integration, when the sync runs, then AIAD has no data from it.
- [ ] Tests: Integration tests with synthetic Notion responses; names contain REQ-005, REQ-057. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-005")`, or `REQ-005` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/teamos`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-136 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
