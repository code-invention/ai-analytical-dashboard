# AIAD-449: Wire the fair-share limiter into the chat entry and return 429 with Retry-After

**Story:** AIAD-93 · **Requirement IDs:** REQ-081 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-207
**Branch:** `feat/AIAD-449-wire-fair-share-limiter` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`)

## Goal
A `FairShareLimiter` in the `api` process guards each provider call of a chat turn: a tenant over its fair share gets HTTP 429 with a `Retry-After` header, and `AI_PROVIDER_TPM_LIMIT` turns the limiter on.

## Context
- Files to change or add:
  - `backend/src/aiad/config.py`: a `Settings` field for `AI_PROVIDER_TPM_LIMIT`. The limiter is off when it is not set.
  - `backend/src/aiad/agent/`: one `FairShareLimiter` (AIAD-207) per `api` process. Call `acquire` with a token estimate before each provider call of a chat turn in the `api` process. The resumed turns in the `worker` do not pass the limiter (`docs/architecture.md` §6).
  - `backend/src/aiad/api/`: map `FairShareExceeded` to HTTP 429 with a `Retry-After` header and the standard error body.
  - `docs/api/openapi.yaml`: the 429 with `Retry-After` on the chat endpoint.
  - `docs/architecture.md` §12 (and `deploy/.env.example` if it lists AI variables): the `AI_PROVIDER_TPM_LIMIT` variable.
  - `backend/tests/`: tests with REQ-081 in their names.
- Decision to make and document: how the wiring handles a request above the share. `acquire` refuses it while other tenants are active. The wiring must give a clear 429 and must not retry in a loop.
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-081`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

- The limiter has no lock: `acquire` runs only on the event loop (an `async` route; no sync route, no `run_in_threadpool`).
- `FairShareExceeded.retry_after` is a lower bound in seconds and can be below 1: round the `Retry-After` header up to whole seconds, minimum 1.
- `acquire` raises `ValueError` for `tokens > limit`. The wiring maps an oversized estimate to a defined response, not a 500: it caps the estimate at the limit (the provider budget is the hard bound) and logs a warning without content. Document this in the PR.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given `AI_PROVIDER_TPM_LIMIT` is not set, when a chat turn runs, then the limiter is off and no request is refused (REQ-081).
- [ ] Given two tenants under contention through the API, when one tenant is over its share, then it gets 429 with a `Retry-After` header and the standard error body, and the other tenant is served (REQ-081).
- [ ] Given a token estimate above `AI_PROVIDER_TPM_LIMIT`, when a chat turn runs, then the estimate is capped at the limit and the response is not a 500 (REQ-081).
- [ ] Tests: Unit tests with a fake clock; names contain REQ-081. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-081")`, or `REQ-081` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q -k req_081`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-449 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
