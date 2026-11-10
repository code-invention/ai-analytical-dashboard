# AIAD-156: Show sync status and data freshness: GET /api/freshness and the header indicator

**Story:** AIAD-25 · **Requirement IDs:** REQ-013, REQ-075, REQ-036 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-138, AIAD-126
**Branch:** `feat/AIAD-156-freshness-indicator` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
Vertical slice: `GET /api/freshness` returns the last successful sync time and last status per source of the active tenant; a header indicator on every data page shows them and a text warning when a source failed or is older than 60 minutes.

## Context
- Files to change or add:
  - `backend/src/aiad/api/freshness.py`, `backend/tests/api/test_freshness.py`
  - `frontend/src/components/FreshnessIndicator.tsx`, `FreshnessIndicator.test.tsx`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-013`, `### REQ-075`, `### REQ-036`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a source synced 70 minutes ago, when a page loads, then the indicator shows a warning with text, not only color (REQ-013).
- [ ] Given a user of tenant A, when it calls the endpoint, then it sees only tenant A sources.
- [ ] Tests: pytest + Vitest; names contain REQ-013. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-013")`, or `REQ-013` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_freshness.py && cd ../frontend && npm test -- FreshnessIndicator`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-156 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
