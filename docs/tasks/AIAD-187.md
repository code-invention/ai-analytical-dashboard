# AIAD-187: Run axe-core on every page and the E2E suite on Chromium and Firefox in CI

**Story:** AIAD-88 · **Requirement IDs:** REQ-076, REQ-083 · **Labels:** qa · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Changes a GitHub workflow; ADR-010 requires the Tech Lead to review workflow changes by hand (PR #6 review).
**Depends on:** AIAD-170, AIAD-179; AIAD-319, AIAD-321, AIAD-324, AIAD-325, AIAD-326 (added 2026-12-04: run the axe check on the restyled pages, after the last UI task of each page)
**Branch:** `test/AIAD-187-axe-and-browser-matrix` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`)

## Goal
CI runs the Playwright suite against a local Compose stack with synthetic data in the Chromium and Firefox projects, and an axe-core check on every route (0 serious or critical); an English-only check fails on untranslated keys.

## Context
- Files to change or add:
  - `frontend/e2e/a11y.spec.ts` (iterates the route list)
  - `.github/workflows/ci.yml` (e2e job)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-076`, `### REQ-083`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- Workflow handoff (ADR-014): the agent token cannot push `.github/workflows/`. Commit the change on the branch and do not push. Tell the Orchestrator; the Tech Lead pushes the branch with the full login, and the Orchestrator then opens the PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given every route, when axe runs, then 0 serious or critical violations (REQ-076).
- [ ] Given both browsers, when the suite runs, then all tests pass (REQ-083).
- [ ] Tests: This task is the test; names contain REQ-076, REQ-083. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-076")`, or `REQ-076` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npx playwright test --project=chromium --project=firefox`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-187 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
