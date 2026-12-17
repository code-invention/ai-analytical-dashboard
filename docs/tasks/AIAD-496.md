# AIAD-496: Asana connector: backfill and incremental sync of projects and tasks

**Story:** AIAD-488 · **Requirement IDs:** REQ-098, REQ-007, REQ-008, REQ-011 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — Import of source data of a tenant with paging and resume (personal data: assignee ID). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-495
**Branch:** `feat/AIAD-496-asana-backfill-incremental` off `development` · **Approx. changed lines:** 390
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
The Asana connector imports the selected projects and their tasks into `raw.record` and keeps them current: a first import of 24 months with resume, and an hourly sync of the changes.

## Context
- Design: `docs/architecture.md` §5.3 "Sync".
- Backfill: for each selected project, the project record, then `GET /tasks` with `project` and `completed_since` = 24 months ago. Asana then returns each open task and each task completed in the window. Incremental: for each selected project, first `GET /projects/{gid}` again, so that a new name, new dates or the archive flag reach the project record, then `GET /tasks` with `project` and `modified_since`. A project that Asana no longer returns is a case of the reconciliation (AIAD-498).
- Pages: `limit=100` and the `offset` token of Asana. The cursor has the project and the offset token, so a resume continues in the same project. An offset token expires: when Asana refuses a stored token, the connector starts that project again from its first page. The upserts are idempotent.
- One record for each task. The record lists the selected projects of the task with the section name in each of them (from the memberships of the task). A project that is not selected is not listed.
- The default rate budget applies (60 requests in a minute, half of it used). The Asana limit of a free workspace is 150 requests in a minute.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-098`, `### REQ-007`, `### REQ-008`, `### REQ-011`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- Tasks or projects in `core`, link suggestions and the reconciliation (AIAD-498).
- The Admin API (AIAD-497).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given two selected projects with more than 100 tasks each, when the backfill runs, then each open task and each task completed in the last 24 months is in `raw.record`, and a task completed before the window is not (REQ-098, REQ-007).
- [ ] Given a backfill that stops in the middle of a project, when it runs again, then it continues from the stored cursor and creates no second record of a task (REQ-007).
- [ ] Given a stored offset token that Asana refuses, when the backfill continues, then it reads that project again from its first page, ends with success and creates no second record (REQ-007).
- [ ] Given a task in two selected projects and in one project that is not selected, when AIAD stores it, then there is one record with the two selected projects and their section names (REQ-098).
- [ ] Given a task that changed or that a user completed after the last run, when the incremental sync runs, then the record has the new values (REQ-008).
- [ ] Given a selected project that a user renamed or archived after the last run, when the incremental sync runs, then the project record has the new values, and the run sends one project request for each selected project (REQ-098, REQ-008).
- [ ] Given a project that the config does not list, then the connector sends no request for it (REQ-098).
- [ ] Given a 429 from Asana, then the connector waits `Retry-After` and continues inside the budget (REQ-011).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-098")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/asana`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-496 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
