# AIAD-389: E2E: connect a source, choose what to sync, start the first import and review clients (Chromium and Firefox)

**Story:** AIAD-366 · **Requirement IDs:** REQ-087, REQ-088, REQ-089, REQ-090, REQ-091, REQ-092, REQ-093, REQ-094, REQ-076 · **Labels:** qa · **Estimate:** M · **Sprint:** 3 (rank 2908)
**Risk:** risk:low — Tests only. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-374, AIAD-376, AIAD-378
**Branch:** `feat/AIAD-389-data-sources-e2e` off `development` · **Approx. changed lines:** 300
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
One Playwright spec proves the critical path of the Data sources page end to end, with keyboard only and axe (axe in Chromium; end-to-end tests in Chromium and Firefox).

## Context
- Existing E2E: `frontend/e2e/*.spec.ts` and the axe suite of AIAD-187. Use the same API mocking as the existing specs (Playwright route handlers) with synthetic data only.
- Path: Admin opens Data sources from the sidebar → Connect MOCO → wrong key (message) → right key (pass) → step 3 text → step 4 "Start now" with confirmation → card "First import running" → finished result line → TeamOS Review clients with the anonymised look-alike example → "Create clients from TeamOS" → summary. A non-Admin sees no sidebar entry and the no-access page.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-087`, `### REQ-088`, `### REQ-089`, `### REQ-090`, `### REQ-091`, `### REQ-092`, `### REQ-093`, `### REQ-094`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] The spec passes on Chromium and Firefox in CI, and axe in Chromium reports 0 serious or critical violations on each step (REQ-076).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-087")`, or `REQ-087` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npx playwright test e2e/data-sources.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-389 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
