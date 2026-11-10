# AIAD-175: Add the propose_widget tool with interrupt and the proposal SSE event

**Story:** AIAD-54 · **Requirement IDs:** REQ-042, REQ-040 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-161, AIAD-146
**Branch:** `feat/AIAD-175-propose-widget-interrupt` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
`propose_widget(spec, target_widget_id?)` validates the spec, stores a pending proposal in the checkpoint (spec hash, user, dashboard), pauses the graph with `interrupt()`, and emits a `proposal` event with ID, proposed spec and, for a change, the current spec; nothing is written to `app` tables.

## Context
- Files to change or add:
  - `backend/src/aiad/agent/tools/propose_widget.py`
  - `backend/tests/agent/tools/test_propose_widget.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-042`, `### REQ-040`).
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
- [ ] Given a proposal, when it is shown, then no row in any `app` table changed (REQ-042).
- [ ] Given an API restart, when the user reopens the session, then the proposal is still pending (REQ-040).
- [ ] Tests: Integration tests; names contain REQ-042. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-042")`, or `REQ-042` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/tools/test_propose_widget.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-175 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
