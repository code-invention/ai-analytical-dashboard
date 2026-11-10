# AIAD-162: Add chat session endpoints and the SSE message stream

**Story:** AIAD-47 · **Requirement IDs:** REQ-035, REQ-036, REQ-040, REQ-072 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Data migration (`0019_chat_session`) that stores the chat questions and answers of users (personal data) for 12 months. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-161, AIAD-125
**Branch:** `feat/AIAD-162-chat-sessions-sse` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)

## Goal
`GET/POST /api/chat/sessions`, `GET/DELETE /api/chat/sessions/{id}` (owner only) and `POST /api/chat/sessions/{id}/messages` returning `text/event-stream` with events `status`, `token`, `widget`, `proposal`, `sources`, `error`, `done` and a comment heartbeat every 10 s.

## Context
- Files to change or add:
  - `backend/src/aiad/api/chat.py`, `backend/src/aiad/agent/stream.py`
  - `backend/migrations/versions/0019_chat_session.py`
  - `backend/tests/api/test_chat.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-035`, `### REQ-036`, `### REQ-040`, `### REQ-072`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Management only; CSRF on POST.
- Add endpoints to `tests/isolation/test_endpoints.py`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a question, when the stream starts, then the first `token` event arrives before `done` (REQ-035).
- [ ] Given another user, when it opens my session, then AIAD returns 404 (REQ-040).
- [ ] Given any answer from data, when `done` arrives, then a `sources` event with metrics, versions, freshness and queries came before it (REQ-036).
- [ ] Tests: Integration tests with a fake model and an SSE client; names contain REQ-035, REQ-040. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-035")`, or `REQ-035` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_chat.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-162 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
