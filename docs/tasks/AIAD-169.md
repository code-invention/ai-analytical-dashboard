# AIAD-169: Enforce monthly AI token and cost caps per tenant in the guard node and add the caps API

**Story:** AIAD-72 · **Requirement IDs:** REQ-060, REQ-081 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Data migration (`0020_ai_cap`) on tenant-scoped data with row-level security. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-161, AIAD-160
**Branch:** `feat/AIAD-169-ai-caps-guard` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`)

## Goal
`app.ai_cap` per tenant; `GET/PUT /api/admin/ai-caps`; the `guard` node reads month-to-date tokens and cost from `app.audit_event` (cached for one minute); at 80% Admins see a warning flag; at 100% the API returns 429 problem details and does not call the provider.

## Context
- Files to change or add:
  - `backend/src/aiad/agent/guard.py`, `backend/src/aiad/admin/ai_caps.py`
  - `backend/migrations/versions/0020_ai_cap.py`
  - `backend/tests/agent/test_caps.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-060`, `### REQ-081`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a tenant at its cap, when a user asks, then AIAD returns 429 with a clear "monthly limit reached" message and the provider mock gets no call (REQ-060, REQ-081).
- [ ] Given a new cap, when saved, then the next question uses it.
- [ ] Tests: Integration tests with a provider mock; names contain REQ-060, REQ-081. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-060")`, or `REQ-060` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_caps.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-169 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
