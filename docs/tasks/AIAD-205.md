# AIAD-205: Add the AI usage API per day and month with share of cap

**Story:** AIAD-71 · **Requirement IDs:** REQ-059, REQ-060 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-160, AIAD-169
**Branch:** `feat/AIAD-205-ai-usage-api` off `development`
**ADRs:** ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`)

## Goal
`GET /api/admin/ai-usage?granularity=day|month` sums tokens and cost from `app.audit_event` for the tenant and returns the share of the current caps.

## Context
- Files to change or add:
  - `backend/src/aiad/admin/ai_usage.py`
  - `backend/tests/admin/test_ai_usage.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-059`, `### REQ-060`).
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
- [ ] Given audit rows, when queried, then totals per day and month match (REQ-059).
- [ ] Given a cap, when queried, then usage shows as a share of it.
- [ ] Tests: Integration tests; names contain REQ-059. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-059")`, or `REQ-059` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_ai_usage.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-205 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
