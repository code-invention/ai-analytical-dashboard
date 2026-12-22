# AIAD-498: Asana projects in core.project, link suggestions, reconciliation and synthetic data

**Story:** AIAD-488 · **Requirement IDs:** REQ-098, REQ-009, REQ-016, REQ-017, REQ-078 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — Removes records from `raw` and `core` at the reconciliation in the shared `sync/reconcile.py`; the records hold the assignee ID (personal data). No auth and no migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-496
**Branch:** `feat/AIAD-498-asana-core-projects-reconcile` off `development` · **Approx. changed lines:** 380
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
Asana projects are in `core.project`, so an Admin links them to clients on the mapping screen. The nightly reconciliation removes Asana records that left the selection. The synthetic data set has Asana data.

## Context
- Design: `docs/architecture.md` §5.3 "Mapping into `core`" and "Sync".
- New file `backend/src/aiad/connectors/asana/core_mapping.py`: a project goes to `core.project` with `source = 'asana'`: name, status from the archived flag (use the status words that the other sources use), start and end date from the project dates.
- Asana joins `LINK_SOURCES` in `backend/src/aiad/sync/hooks.py`, so the link suggestions include Asana projects.
- Tasks stay in `raw.record`. They never go to `core.issue`: the issue aggregate (`backend/src/aiad/metrics/refresh.py`) and `curated.v_project_risk` (migration 0057) read every row of `core.issue` without a source filter.
- Reconciliation (`backend/src/aiad/sync/reconcile.py`): the IDs of the selected projects and of the tasks in them. A task that left all selected projects goes. A deselected project goes from `raw` and `core`. The mass-delete guard applies (AIAD-351).
- `backend/src/aiad/synthetic/generator.py`: Asana projects and tasks for the synthetic tenant, with invented names only.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-098`, `### REQ-009`, `### REQ-016`, `### REQ-017`, `### REQ-078`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
- Design: `docs/architecture.md` §5.3 (Asana source) and §5.4 (sign-in connections); ADR-009 Amendment 2026-12-17. The ADR wins over this brief where they differ. Research and provider facts: `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The browser never receives a token (REQ-068). No token, code, verifier, client secret or key in a log, an audit row or a response (REQ-070).
- Read-only access to each source: GET requests only, apart from the POST paths that a source documents as read-only search (REQ-002, REQ-067).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log. A test never calls a real provider: use a fake transport.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Tech Lead.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`). Agents cannot read `.env` files: a person adds a name to `deploy/.env.example`.

## Out of scope
- Tasks, people or sections in `core`; an Asana metric, widget or Client 360 section (decision D1).
- A change of the Jira views or aggregates.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an imported Asana project, then `core.project` has it with `source = 'asana'`, its name, its status and its dates (REQ-098, REQ-016).
- [ ] Given a tenant with Jira issues, when an Asana import with tasks runs, then `core.issue`, the issue aggregate and `curated.v_project_risk` hold the same rows and figures as before the import (REQ-098).
- [ ] Given Asana projects in `core.project`, when the link suggestion run starts, then it includes them, and the mapping API returns them with the source `asana` (REQ-017).
- [ ] Given a task that left all selected projects or that Asana deleted, when the reconciliation runs, then AIAD removes its record (REQ-009).
- [ ] Given a project that the Admin deselected, when the reconciliation runs, then AIAD removes the project from `raw` and `core` and the tasks that are in no other selected project (REQ-009).
- [ ] Given a reconciliation that removes more records than the limit of the mass-delete guard, then the guard stops it and "Manage" can show the counts (REQ-009).
- [ ] Given the synthetic generator, then it creates Asana projects and tasks without a real name, and the never-store test passes (REQ-078).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-098")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/asana tests/sync/test_reconcile.py tests/metrics`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-498 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
