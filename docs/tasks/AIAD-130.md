# AIAD-130: Build the source HTTP client: GET only, rate budgets, 429 handling and a call recorder

**Story:** AIAD-23 · **Requirement IDs:** REQ-011, REQ-067, REQ-002 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Data migration (`0008_source_budget`) on tenant-scoped data with row-level security. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-127
**Branch:** `feat/AIAD-130-source-http-client-budgets` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
One `SourceClient` (httpx) that allows only GET (and the documented read-only POST search endpoints listed per source), reads remaining-request headers, slows down under the reserve, uses at most `SOURCE_QUOTA_SHARE` (0.5) of the remaining quota (MOCO max 60 per 2 minutes), waits `Retry-After` on 429 without failing, persists budgets to `app.source_budget`, and a test recorder that fails on any write method.

## Context
- Files to change or add:
  - `backend/src/aiad/sync/http.py`, `sync/budget.py`
  - `backend/migrations/versions/0008_source_budget.py`
  - `backend/tests/sync/test_http.py`, `backend/tests/sync/recorder.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-011`, `### REQ-067`, `### REQ-002`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- SSRF guard: base URL checked against the per-source domain allow-list (MOCO `*.mocoapp.com`, Jira `*.atlassian.net`, fixed Notion and HubSpot hosts), HTTPS, port 443, no IP literals or private ranges (architecture §8 A10).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a 429 with `Retry-After: 3`, when the client gets it, then it waits 3 s and retries, and the run is not failed (REQ-011).
- [ ] Given a PUT, PATCH, POST (not allow-listed) or DELETE, when a connector calls it, then the client raises before sending (REQ-067).
- [ ] Given MOCO, when backfill and incremental run together, then the client sends at most 60 requests per 2 minutes per tenant.
- [ ] Given a base URL `https://10.0.0.1`, when saved, then it is rejected.
- [ ] Tests: Unit tests with `respx` and a fake clock; names contain REQ-011, REQ-067. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-011")`, or `REQ-011` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_http.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-130 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
