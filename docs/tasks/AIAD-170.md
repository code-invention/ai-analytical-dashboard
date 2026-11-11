# AIAD-170: Build the chat panel with streamed answers, sessions and inline widgets

**Story:** AIAD-47 · **Requirement IDs:** REQ-035, REQ-072, REQ-040, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-162, AIAD-148
**Branch:** `feat/AIAD-170-chat-panel-streaming` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
A chat panel streams `token` events into the answer, renders `widget` events with the `WidgetRenderer`, shows `status` steps, shows the stop message on `error`, lists the user's sessions and continues an old session.

## Context
- Files to change or add:
  - `frontend/src/features/chat/ChatPanel.tsx`, `chat/useChatStream.ts`, `chat/SessionList.tsx`
  - tests next to the components; `frontend/e2e/chat.spec.ts` (mocked SSE)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-035`, `### REQ-072`, `### REQ-040`, `### REQ-076`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Live region for streamed text; keyboard send and focus management (REQ-076).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a streamed answer, when tokens arrive, then text appears before `done` (REQ-035).
- [ ] Given an `error` event after 30 s, when shown, then the user sees a clear message (REQ-072).
- [ ] Tests: Vitest for the stream hook; Playwright with a mocked SSE route; names contain REQ-035. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-035")`, or `REQ-035` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/chat && npx playwright test e2e/chat.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-170 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
