# AIAD-161: Build the LangGraph agent graph: guard, agent loop, answer, 30 s deadline

**Story:** AIAD-47 · **Requirement IDs:** REQ-035, REQ-072, REQ-040, REQ-036 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-159, AIAD-144, AIAD-160
**Branch:** `feat/AIAD-161-agent-graph-skeleton` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)

## Goal
One graph per question: `guard` → `agent` (ReAct loop, at most `AI_MAX_TOOL_CALLS` = 8) → `answer`, with the Postgres checkpointer, the audit callback, a 30 s deadline (`AI_ANSWER_TIMEOUT_SECONDS`) that ends with a clear stop message, a system prompt that answers in the question's language, says "not sure" when no tool result supports a number, and calls `get_metric` before `run_curated_sql`.

## Context
- Files to change or add:
  - `backend/src/aiad/agent/graph.py`, `agent/prompts.py`, `agent/state.py`
  - `backend/tests/agent/test_graph.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-035`, `### REQ-072`, `### REQ-040`, `### REQ-036`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Tenant, user and roles come from the session, never from tool arguments (ADR-006).
- Pin LangGraph versions.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a scripted fake model that loops, when the deadline passes, then the graph stops and returns the stop message (REQ-072).
- [ ] Given a restart between two turns, when the session continues, then the history is there (REQ-040).
- [ ] Tests: Unit tests with a fake model; names contain REQ-035, REQ-072. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-035")`, or `REQ-035` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_graph.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-161 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
