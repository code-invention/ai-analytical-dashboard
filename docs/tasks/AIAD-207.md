# AIAD-207: Add the fair-share limiter for the provider tokens-per-minute budget

**Story:** AIAD-93 · **Requirement IDs:** REQ-081 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-169
**Branch:** `feat/AIAD-207-ai-fair-share-limiter` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`)

## Goal
A limiter in the `api` process gives each active tenant at least 1/n of `AI_PROVIDER_TPM_LIMIT` under contention and returns 429 to a tenant over its share; idle share is lent to busy tenants.

## Context
- Files to change or add:
  - `backend/src/aiad/agent/fair_share.py`
  - `backend/tests/agent/test_fair_share.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-081`).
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
- [ ] Given 3 tenants at full load in a simulation, when 1,000 requests run, then each gets at least 1/3 of the grants (REQ-081).
- [ ] Tests: Unit tests with a fake clock; names contain REQ-081. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-081")`, or `REQ-081` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_fair_share.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-207 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
