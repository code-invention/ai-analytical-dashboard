# AIAD-144: Build the provider-agnostic model layer for OpenAI and Azure OpenAI

**Story:** AIAD-91 · **Requirement IDs:** REQ-079, REQ-059 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Carries tenant personal data in prompts to the AI provider (OpenAI EU projects, ADR-005 amendment, 2026-11-16; PR #6 review). Until 2026-11-16 the data went outside the EU (standard OpenAI API, Gate 2 decision 9). The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-104
**Branch:** `feat/AIAD-144-provider-agnostic-model-layer` off `development`
**ADRs:** ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`)

## Goal
`aiad.ai_provider` exposes `chat()`, `chat_stream()` and `embed()` with adapters `openai` and `azure_openai` chosen by `AI_PROVIDER`; every call sends `store=false`, returns token counts, and computes cost from `AI_PRICE_TABLE`.

## Context
- Files to change or add:
  - `backend/src/aiad/ai_provider/base.py`, `ai_provider/openai.py`, `ai_provider/azure.py`, `ai_provider/pricing.py`
  - `backend/tests/ai_provider/test_contract.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-079`, `### REQ-059`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- OpenAI EU projects (ADR-005 amendment, 2026-11-16): the `openai` adapter reads `OPENAI_BASE_URL` (`https://eu.api.openai.com/v1` in every environment; Dev and Staging now, Production before Gate 4 (AIAD-216)) and never hard-codes the host. `OPENAI_BASE_URL` is a required setting with no default; the app fails fast at start-up if it is missing. Use only endpoints and models that OpenAI lists as eligible for EU residency; check the current list when you pick the defaults and record the result in the PR. `AI_PRICE_TABLE` includes the 1.1 times EU rate for models released on or after 2026-03-05.
- No provider SDK type leaks out of the package.
- API keys only from settings; never logged (REQ-070).
- Use the official `openai` Python SDK (MIT) for both adapters.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the same contract test suite, when it runs with `AI_PROVIDER=openai` and with `azure_openai` (both mocked), then all tests pass without code changes (REQ-079).
- [ ] Given a call, when it returns, then usage tokens and cost are present.
- [ ] Given any `chat()`, `chat_stream()` or `embed()` call with either adapter, when it is sent, then the request payload has `store=false`; a contract test with a mocked provider asserts the sent payload (REQ-079; handover from AIAD-103).
- [ ] Given the chosen chat, small and embedding models and the endpoints the adapter calls, when the PR is opened, then the PR records the EU-eligibility check for each of them against OpenAI's current EU residency list, with the date of the check (ADR-005 amendment, REQ-079).
- [ ] Given `AI_PRICE_TABLE`, when it computes the cost for a model released on or after 2026-03-05, then the cost is 1.1 times the global rate; for an older model (for example `text-embedding-3-small`) it is the global rate. A unit test asserts both cases (REQ-059).
- [ ] Given the settings, when `OPENAI_BASE_URL` is missing with `AI_PROVIDER=openai`, then the app fails fast at start-up with a clear error; no host is hard-coded in the package (a test asserts both) (ADR-005 amendment, REQ-079).
- [ ] Tests: Contract tests with `respx` mocks; names contain REQ-079. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-079")`, or `REQ-079` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/ai_provider`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-144 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
