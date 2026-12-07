# AIAD-367: Record connector changes in the audit log with a new step type admin_change

**Story:** AIAD-14 · **Requirement IDs:** REQ-002, REQ-055, REQ-070 · **Labels:** backend · **Estimate:** S · **Sprint:** 2 (rank 311.5)
**Risk:** risk:high — A migration changes a CHECK constraint on `app.audit_event` (data migration), and the change touches the credential endpoints (auth-relevant Admin API). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `feat/AIAD-367-audit-connector-changes` off `development` · **Approx. changed lines:** 180
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
Every connector change that an Admin makes writes one row in `app.audit_event` with `step_type = 'admin_change'`: the Admin, the tenant, the source, the action and the time, and never a secret (REQ-002, last criterion).

## Context
- Today `app.audit_event.step_type` allows only `question`, `model_call`, `tool_call`, `sql`, `approval` (CHECK in `backend/migrations/versions/0025_audit_event.py`). `backend/src/aiad/audit/writer.py` has `StepType` with the same values.
- Files to change or add: a new Alembic migration (next free number in `backend/migrations/versions/`) that replaces the CHECK with one that also allows `admin_change`; `backend/src/aiad/audit/writer.py` (`StepType`); a small helper `backend/src/aiad/admin/audit.py` with `record_admin_change(session, context, action, source)`; calls in `backend/src/aiad/admin/connectors.py` (`put_credentials`, `put_config`).
- Actions (`tool_name`): `connector.access_saved` (no stored access before), `connector.access_replaced` (stored access before), `connector.selection_changed` (`PUT /api/admin/connectors/{source}` with a changed selection key), `connector.enabled_changed`. Later tasks add `connector.access_removed`, `connector.paused`, `connector.resumed`, `connector.import_started_now` and `connector.cleanup_confirmed` (AIAD-352) with the same helper. Rank 311.5: this task comes before AIAD-352, which depends on it. `input_summary` = `source=<api source name>` only.
- Write the row in the same transaction as the change (the request `TenantSession`), so a rolled-back change leaves no row and a saved change always has one. Check that the insert policy of `app.audit_event` (migration 0025) lets `aiad_app` insert with the session context; `user_id` is the Admin of `AdminContext`.
- Readers of `app.audit_event` that count AI usage (`backend/src/aiad/agent/guard.py` month-to-date usage, the REQ-059 usage query) must count AI step types only. Read each `FROM app.audit_event` query in `backend/src`; add a `step_type` filter where a count would change. Design: docs/architecture.md §5.2 "Data sources page" ("Audit of connector changes").
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-002`, `### REQ-055`, `### REQ-070`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No secret, no base URL with a token, no source record value in any audit column.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- New endpoints (connect, pause, remove access, start now): their tasks call the helper.
- An audit screen: REQ-056 covers it.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an Admin who saves access for a source without stored access, when `PUT /api/admin/connectors/{source}/credentials` returns 204, then one `admin_change` row with `tool_name = connector.access_saved`, the Admin, the tenant and `source=<name>` exists (REQ-002).
- [ ] Given stored access, when the Admin saves access again, then the row says `connector.access_replaced` (REQ-002).
- [ ] Given a changed selection, when `PUT /api/admin/connectors/{source}` saves it, then one `connector.selection_changed` row exists; given a 422, then no row exists (REQ-002).
- [ ] Given any audit row of this task, when the test reads every column, then the synthetic secret value does not occur (REQ-002, REQ-070).
- [ ] Given `admin_change` rows, when the cap guard computes month-to-date usage, then the result is the same as without them (REQ-055).
- [ ] The migration upgrades and downgrades on a database with existing rows (the downgrade deletes no AI row; it fails fast if `admin_change` rows exist and says so).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-002")`, or `REQ-002` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_audit.py tests/agent`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-367 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
