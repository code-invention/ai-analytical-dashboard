# AIAD-163: Add the get_metric agent tool with definition version and freshness

**Story:** AIAD-49 · **Requirement IDs:** REQ-037, REQ-036, REQ-019 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-161, AIAD-147
**Branch:** `feat/AIAD-163-tool-get-metric` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)

## Goal
`get_metric(metric, dimensions, period, filters)` reuses the query compiler under `SET LOCAL ROLE aiad_ai` and returns rows, the definition version and status, and freshness per source.

## Context
- Files to change or add:
  - `backend/src/aiad/agent/tools/get_metric.py`
  - `backend/tests/agent/tools/test_get_metric.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-037`, `### REQ-036`, `### REQ-019`).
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
- [ ] Given a metric question, when the tool runs, then the result carries the definition version and freshness (REQ-036).
- [ ] Given a user of tenant A, when the tool runs, then only tenant A rows return (REQ-037).
- [ ] Tests: Integration tests; names contain REQ-037. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-037")`, or `REQ-037` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/tools/test_get_metric.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-163 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
