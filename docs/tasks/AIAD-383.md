# AIAD-383: Count a confirmed Jira deselect in "Change what to sync" as the reconcile guard confirmation (deselected projects only)

**Story:** AIAD-21 · **Requirement IDs:** REQ-009, REQ-010, REQ-091, REQ-095 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 3 (rank 2902.5)
**Risk:** risk:high — It lets a reconcile delete stored records (personal data) without the guard stop, for the deselected Jira projects only. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-351, AIAD-352, AIAD-382
**Branch:** `feat/AIAD-383-reconcile-guard-deselect-confirm` off `development` · **Approx. changed lines:** 260
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
When an Admin deselects Jira projects in "Change what to sync" and confirms the removal warning, the reconcile that follows deletes the issues and sprints of those projects without a guard stop. Every other entity stays guarded.

## Context
- Tech Lead 2026-12-07 via main session: Q3 (b): the deselect warning of the dialog counts as the confirmation, for the deselected projects only. The #263 review noted that this dialog does not exist yet, so this part is split from AIAD-351 and depends on the Manage panel, which carries "Change what to sync". Until this task ships, an Admin confirms a stopped run with "Confirm the cleanup" in Manage or the AIAD-352 API.
- Backend: `PUT /api/admin/connectors/jira` (`backend/src/aiad/admin/connectors.py`) accepts `confirmRemoval: true`; only then, and only when projects were removed from the selection, it queues the reconcile with `payload = {"source": "jira", "deselectedProjects": [...]}`. The guard in `backend/src/aiad/sync/reconcile.py` (AIAD-351) does not count the rows of issues and sprints that belong to those project keys; it still counts every other row. A TeamOS database change never skips the guard: a wrong database is the case the guard is for.
- Frontend: the removal warning of "Change what to sync" (Manage panel) sends `confirmRemoval: true` after the Admin confirms.
- Audit: `connector.selection_changed` (existing helper `backend/src/aiad/admin/audit.py`) also records that the removal was confirmed.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-009`, `### REQ-010`, `### REQ-091`, `### REQ-095`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Project keys only in the payload; no source record value.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- Any other source.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a confirmed deselect of a project that holds 40% of the issues, then the reconcile deletes its issues and ends `success` (REQ-009, REQ-010).
- [ ] Given the same deselect without `confirmRemoval`, then the guard stops the run as before (REQ-009).
- [ ] Given a confirmed deselect and a listing that also misses 30% of the issues of a selected project, then the guard stops the run (REQ-009).
- [ ] Given the Manage warning, when the Admin confirms, then the PUT carries `confirmRemoval: true` (REQ-091, REQ-095).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-009")`, or `REQ-009` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_reconcile.py tests/admin/test_connector_config.py && cd ../frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-383 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
