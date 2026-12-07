# AIAD-392: Connect Jira with OAuth as the AIAD service user (stage 3, deferred)

**Story:** AIAD-362 · **Requirement IDs:** REQ-097, REQ-004, REQ-002, REQ-068 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** not planned (rank 5030)
**Risk:** risk:high — OAuth flow and token storage (auth, secrets). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-390, AIAD-384
**Branch:** `feat/AIAD-392-jira-oauth` off `development` · **Approx. changed lines:** 390
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
**Deferred (stage 3).** An Admin connects Jira by signing in to Atlassian as the AIAD service user of the tenant (OQ-52 a), with the same state, storage, stop and token-end rules as Notion OAuth.

## Context
- Do not start until the Tech Lead reactivates REQ-097 for a tenant and the Atlassian app is registered (dependency). Reuse the Notion OAuth pattern and the ADR-009 amendment. Scopes: only the read scopes that REQ-004 needs.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-097`, `### REQ-004`, `### REQ-002`, `### REQ-068`, and the section "Data sources page" before `### REQ-087`.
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
- [ ] The REQ-097 criteria for Jira pass with a fake Atlassian token endpoint.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-097")`, or `REQ-097` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_jira_oauth.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-392 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
