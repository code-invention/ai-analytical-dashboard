# AIAD-155: Add the connector config API with Jira project selection and sync filters

**Story:** AIAD-22 · **Requirement IDs:** REQ-010, REQ-001 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-131, AIAD-134, AIAD-271
**Scope note (MOCO scope, Management 2026-11-30):** The config API must not read or write `app.connector.config.areas` for MOCO (REQ-086, OQ-47a decided, Tech Lead 2026-11-30: only the `aiad_owner` CLI of AIAD-267 changes it). Keep other config keys and the `areas` key intact on update.
**Branch:** `feat/AIAD-155-connector-config-jira-projects` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
`PUT /api/admin/connectors/{source}` saves enable flag and filters; `GET /api/admin/connectors/jira/projects` lists projects with TAL marked not selectable; saving changed filters queues a reconciliation for the removed scope.

## Context
- Files to change or add:
  - `backend/src/aiad/admin/connectors.py`
  - `backend/tests/admin/test_connector_config.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-010`, `### REQ-001`).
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
- [ ] Given TAL in a save request, when it is saved, then AIAD returns 422 (REQ-010).
- [ ] Given changed filters, when saved, then the next sync applies them and a reconcile job exists.
- [ ] Given a MOCO config update that holds an `areas` key (to set it) or omits it (to remove it), when it is saved, then the stored `config.areas` is unchanged: a request with `areas` returns 422, and an update without it keeps the stored value (REQ-086, OQ-47a).
- [ ] Tests: Integration tests; names contain REQ-010. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-010")`, or `REQ-010` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_config.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-155 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
