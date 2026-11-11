# AIAD-120: Build the tenant isolation test suite (schema, isolation, pool, settings, grant and policy tests)

**Story:** AIAD-78 · **Requirement IDs:** REQ-066, REQ-067, REQ-016, REQ-085, REQ-055 · **Labels:** qa · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Changes a GitHub workflow; ADR-010 requires the Tech Lead to review workflow changes by hand (PR #6 review).
**Depends on:** AIAD-119, AIAD-118
**Branch:** `test/AIAD-120-tenant-isolation-suite` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
One pytest suite proves isolation: it reads every table of `raw`, `core`, `curated`, `app`, `agent` from `information_schema`, queries each as a user of each tenant (3 tenants + `eval`) and expects 0 foreign rows; plus the schema, pool, settings, grant and policy tests of architecture §3.4.

## Context
- Files to change or add:
  - `backend/tests/isolation/test_isolation.py`, `test_schema.py`, `test_grants.py`, `test_policies.py`
  - `backend/tests/isolation/conftest.py` (seeds every tenant with the synthetic generator)
  - `.github/workflows/ci.yml` (run the suite on every PR; it is part of `build-test`)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-066`, `### REQ-067`, `### REQ-016`, `### REQ-085`, `### REQ-055`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- A new table without a policy must fail the suite automatically (table list from `information_schema`).
- Tenant list from `app.tenant`, so a newly onboarded tenant is included automatically (REQ-085).
- Review finding 1 (PR #5): `test_policies.py` fails on any policy with `cmd = 'ALL'` for `aiad_worker` (and for `aiad_app` on business tables).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- Workflow handoff (ADR-014): the agent token cannot push `.github/workflows/`. Commit the change on the branch and do not push. Tell the Orchestrator; the Tech Lead pushes the branch with the full login, and the Orchestrator then opens the PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given users of each tenant, when the suite runs, then no query returns a row of another tenant (REQ-066).
- [ ] Given `aiad_ai`, when the grant test lists its privileges, then it has SELECT on `curated` only (REQ-067).
- [ ] Given `pg_policies`, when the policy test runs, then no worker policy uses `FOR ALL`.
- [ ] Tests: This task is the test; data endpoint checks are added by each API task to `tests/isolation/test_endpoints.py`. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-066")`, or `REQ-066` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/isolation`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-120 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
