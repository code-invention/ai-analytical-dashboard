# AIAD-147: Compile widget queries to SQL on curated views with allowlists, batching and ETag

**Story:** AIAD-36 · **Requirement IDs:** REQ-024, REQ-027, REQ-071, REQ-036 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Query API over per-person metrics, the same class as AIAD-182 and AIAD-184 (PR #6 review). The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-146, AIAD-140, AIAD-142
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. Utilization, budget burn, revenue, revenue forecast, project margin and unbilled hours are deferred (REQ-019). The metric allowlist holds only metrics in scope: hours and billable ratio (and pipeline and delivery health when AIAD-152 adds them). The curated views of AIAD-140 for utilization and budget burn stay in the database, but the compiler does not allow them.
**Branch:** `feat/AIAD-147-query-compiler` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
`POST /api/query` takes a batch of widget queries, compiles each to parameterised SQL on `curated` only (allowlisted metrics, dimensions, filters, date and client filters), runs them under the user's RLS context, and returns rows plus freshness and metric definition version, with an ETag keyed by tenant, spec and last sync time.

## Context
- Files to change or add:
  - `backend/src/aiad/metrics/compiler.py`, `backend/src/aiad/api/query.py`
  - `backend/tests/metrics/test_compiler.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-024`, `### REQ-027`, `### REQ-071`, `### REQ-036`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Draft definition label (from AIAD-142, PR #106): the query API must return the metric's definition status (REQ-019), the same status as `GET /api/metrics` (`aiad.metrics.definitions`: draft until a version is approved; a metric with no stored version is a draft). `app.metric_definition` is readable only by `aiad_app` sessions with Admin or Management, and `aiad_ai` has no grant: decide here how a widget for another role and an AI answer get the status (an API-side lookup, or a curated view with a grant for `aiad_ai`), and say it in the PR.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Never interpolate user values into SQL (OWASP A03).
- Management role only.
- Add the endpoint to `tests/isolation/test_endpoints.py`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a spec with an unknown dimension or metric, when compiled, then AIAD returns 422.
- [ ] Given a spec with a deferred metric (utilization or budget burn), when compiled, then AIAD returns 422 (REQ-019 partial deferral).
- [ ] Given a date range and client filter, when the batch runs, then each query applies them where the dimension exists and flags `filter_not_applicable` otherwise (REQ-027).
- [ ] Given an unchanged last sync time, when the same request repeats with `If-None-Match`, then AIAD returns 304.
- [ ] Tests: Unit tests for compilation; integration tests for RLS and ETag; names contain REQ-024, REQ-027. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-024")`, or `REQ-024` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/metrics/test_compiler.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-147 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
