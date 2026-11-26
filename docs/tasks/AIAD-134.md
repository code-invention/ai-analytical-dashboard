# AIAD-134: Sync Jira issues, sprints and status changes for selected projects, never TAL

**Story:** AIAD-16 · **Requirement IDs:** REQ-004, REQ-010, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Personal data (assignees) and the TAL exclusion. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-130, AIAD-118
**Branch:** `feat/AIAD-134-jira-connector` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
The Jira connector syncs issues (key, type, status, priority, assignee, dates, sprint, epic), sprints, status-change timestamps and user IDs for the projects selected in `app.connector`, with TAL excluded in code.

## Context
- Files to change or add:
  - `backend/src/aiad/connectors/jira/connector.py`, `jira/mapping.py`
  - `backend/tests/connectors/jira/test_jira.py`, fixtures (synthetic)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-004`, `### REQ-010`, `### REQ-077`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Tech Lead decision (2026-11-26): Jira is an optional connector. Code Invention does not use Jira now and gives no Jira credentials. Build and test the connector with synthetic fixtures; it stays disabled until an Admin saves credentials and enables it.
- Tech Lead decision (2026-11-26): the code and tests use synthetic fixtures only, so this task does not wait for AIAD-102. The first real sync on Dev needs the AIAD-102 credentials.
- TAL is excluded even if selected (constant in code, not config).
- No worklogs, comments, attachments, full history or linked issues (REQ-004, REQ-077).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given TAL in the selection, when the sync runs, then no TAL data is stored (REQ-004).
- [ ] Given payloads with worklogs and comments, when the sync runs, then neither is stored.
- [ ] Given two selected projects, when the sync runs, then only their issues are stored (REQ-010).
- [ ] Tests: Integration tests with the recorder; names contain REQ-004, REQ-010. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-004")`, or `REQ-004` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/jira`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-134 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
