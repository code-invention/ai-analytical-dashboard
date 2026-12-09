# AIAD-381: Add the Manage API: pause, resume and remove access, with audit

**Story:** AIAD-360 · **Requirement IDs:** REQ-095, REQ-002, REQ-009, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 3 (rank 2901)
**Risk:** risk:high — It deletes stored credentials and stops the sync of a source. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-367, AIAD-370, AIAD-201
**Branch:** `feat/AIAD-381-manage-connector-api` off `development` · **Approx. changed lines:** 300
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
An Admin pauses, resumes or removes the access of a source through the API. Removed access keeps every stored record (OQ-53 a), and no more runs follow.

## Context
- Add `POST /api/admin/connectors/{source}/pause`, `POST /{source}/resume` and `DELETE /{source}/credentials` in `backend/src/aiad/admin/connectors.py`; audit `connector.paused`, `connector.resumed`, `connector.access_removed`.
- `paused` lives in `app.connector.config`. `PUT /{source}` must not accept it (keep it out of `CONFIG_KEYS`); `parse_config` (`backend/src/aiad/sync/connector_config.py`) allows it. The scheduler (`backend/src/aiad/sync/scheduler.py`) skips a paused source when it queues, and the backfill, incremental and reconcile handlers check `paused` again when the job runs, so a job queued before the pause does nothing. `enabled` does not change, so AIAD-335 widget visibility does not change.
- A paused source queues nothing from any path: the scheduler, `POST /sync`, `POST /reconcile/confirm` (409), the reconcile of `PUT /{source}` (no job) and the TeamOS `index.update` job (ends without a source request; Orchestrator 2026-12-09).
- `DELETE /credentials` deletes the credential row and sets `paused`, so the scheduler queues no more runs and no hourly failed run follows (architect review 2026-12-07). The connect API clears `paused`. This call deletes no stored record. A paused TeamOS source still removes the chunks of deleted and excluded pages, and its reconcile still purges excluded pages from local data, with no source request (REQ-057, REQ-077).
- Update `docs/runbook.md` and `docs/api/openapi.yaml` for the new endpoints. The deprecated `PUT /{source}/credentials` is removed by AIAD-434, not here.
- Design: docs/architecture.md §5.2 "Data sources page" ("Manage").
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-095`, `### REQ-002`, `### REQ-009`, `### REQ-077`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Migration 0046 adds the DELETE grant and the `admin_delete` policy on `app.connector_credential` for `aiad_app` (0011 granted SELECT, INSERT and UPDATE only). The "credential row is gone" check cannot pass without it. Orchestrator 2026-12-09, Tech Lead confirmation before the merge.
- Out of this PR: removing the deprecated `PUT /{source}/credentials` (AIAD-434 removes it and moves the test set-up to a helper). Until AIAD-434 merges, the deprecated endpoint can store a credential without clearing `paused`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The Manage panel UI.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a paused source, then the scheduler queues no job for it, and a job queued before the pause ends without a source request (REQ-095).
- [ ] Given "remove access", then the credential row is gone, every stored record stays, `paused` is set, and the next scheduler tick queues nothing (REQ-095, OQ-53 a).
- [ ] Given `PUT /{source}` with `paused`, then 422 (REQ-095).
- [ ] Each action writes one audit row without a secret (REQ-002).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-095")`, or `REQ-095` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_manage.py tests/sync/test_scheduler.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-381 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
