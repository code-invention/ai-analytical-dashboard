# AIAD-166: Add live lookup tools for Jira and TeamOS and drop results from saved state

**Story:** AIAD-51 · **Requirement IDs:** REQ-039, REQ-040, REQ-069 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Live access to personal data in sources. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-161, AIAD-134, AIAD-136
**Branch:** `feat/AIAD-166-live-lookup-jira-teamos` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
`live_lookup_jira` (comments, attachments list, history, linked issues) and `live_lookup_teamos` (latest page text) call the connector `live_lookup()` with the tenant's read-only credentials; TAL and excluded pages return nothing; results are wrapped as data blocks and removed from the saved checkpoint state after the turn (answer text stays).

## Context
- Files to change or add:
  - `backend/src/aiad/agent/tools/live_lookup.py`, connector `live_lookup()` in `connectors/jira` and `connectors/teamos`
  - `backend/tests/agent/tools/test_live_lookup.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-039`, `### REQ-040`, `### REQ-069`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Tech Lead decision (2026-12-02): live lookups return no history, comments or attachments for an issue that was ever in TAL or in a project that is not selected (an issue that was ever moved between projects fails closed: any `project` change, and any `Key` change that names a foreign key or whose old key cannot be read), or whose changelog cannot be read fully within `MAX_CHANGELOG_PAGES` (an empty or unreadable page counts as unreadable). The model gets a neutral "No result.". Otherwise they are returned, history capped to the newest 500 entries, with person and account-ID items filtered.
- Tech Lead decision (2026-12-02): the PR size overrun (about +800 lines against 400) is accepted.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a TAL issue key or an excluded page, when looked up, then the tool returns nothing (REQ-039).
- [ ] Given a finished turn, when the checkpoint is read, then no lookup result is in it and nothing was written to `raw`, `core` or `curated`.
- [ ] Tests: Integration tests with the GET-only recorder; names contain REQ-039. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-039")`, or `REQ-039` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/tools/test_live_lookup.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-166 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
