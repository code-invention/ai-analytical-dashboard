# AIAD-299: Show the sources of an answer reopened from chat history

**Story:** AIAD-48 · **Requirement IDs:** REQ-036, REQ-040 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Personal data. `GET /api/chat/sessions/{id}` returns more of the stored chat history: the tool calls of each turn, the args of `run_curated_sql` (query text) and the freshness of the sources. AIAD-162 was `risk:high` for this endpoint. The per-user and per-tenant access checks must stay exactly as they are. The PR merges only after the merge checklist in the `code-host` skill (ADR-014).
**Depends on:** AIAD-171 (Sources panel, PR #187), AIAD-298 (metric contract in `sources`); AIAD-320, AIAD-324 (added 2026-12-04: AIAD-320 and AIAD-324 restyle the chat files (`ChatPanel.tsx`, `AnswerSources.tsx`, `chat.test.tsx`) first)
**Branch:** `feat/AIAD-299-history-sources` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)
**Origin:** Sprint-2 review of 2026-12-03 (AIAD-171, PR #187).

## Goal
An answer that is reopened from chat history shows the same Sources section as when it was streamed: metrics with definition version and draft label, freshness, queries and tool calls (REQ-036).

**Scope decision (planner, 2026-12-03):** in REQ-036 scope. REQ-036 says "Given any answer based on data, when it is shown, then it lists the metrics used (with definition version), the last sync time of each source used and the query or tool calls". A reopened answer is shown, so it must list them. No Tech Lead decision is necessary.

## Context
- Today:
  - `GET /api/chat/sessions/{id}` (`backend/src/aiad/api/chat.py`, `get_session`, about line 102) reads the LangGraph checkpoint state and returns `{"session", "messages": [{"role", "text"}]}`. It keeps only the `HumanMessage` text and the final `AIMessage` text.
  - `useHistory` (`frontend/src/features/chat/api.ts`) maps each message to a `ChatMessage` with `steps: []` and `widgets: []`, and without `sources`.
  - `ChatPanel.tsx` (after PR #187) shows `<AnswerSources>` only when `message.sources !== undefined`.
- Approach (no new table, no migration): the checkpoint already holds the `AIMessage.tool_calls` (name and args) and the `ToolMessage` results of each turn. In `get_session`, walk the messages of each turn (from one `HumanMessage` to the final `AIMessage`). Feed them to the same `_Collector` in `backend/src/aiad/agent/stream.py` (`started(name, args)` and `finished(_tool_result(content))`). Add `"sources"` to the final assistant message of a turn that used a tool. Expose one small public function in `stream.py` for this, so that the live stream and the history give the same shape.
- The `sources` shape: `{"metrics": [{"key", "version", "draft"}], "freshness": [...], "queries": [...], "toolCalls": [...]}` (module docstring of `stream.py`; AIAD-298 fixes the metrics).
- The queries come from the args of the SQL tools (`SQL_TOOLS` in `backend/src/aiad/audit/callback.py`). History is already per user and per tenant (REQ-040 tests in `backend/tests/api/test_chat.py`). Do not widen access.
- Files to change or add:
  - `backend/src/aiad/api/chat.py`, `backend/src/aiad/agent/stream.py`
  - `backend/tests/api/test_chat.py`
  - `frontend/src/features/chat/api.ts` (`useHistory`: pass `sources` through when it is present)
  - `frontend/src/features/chat/chat.test.tsx`
  - `docs/api/openapi.yaml` (add the optional `sources` to the history message schema, if the path is documented there)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-036`, `### REQ-040`).
- Design: `docs/architecture.md` (§6 agent) and ADR-006.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- MOCO scope is reduced (Management 2026-11-30): only users, absences and time entries. Do not add other MOCO data to fixtures or examples.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- No new table and no Alembic migration. Build the sources from the checkpoint.

## Out of scope
- Widgets and status steps of a reopened answer. Note a gap as a comment on the item.
- Changes to `AnswerSources.tsx` (AIAD-171).
- The metric contract itself (AIAD-298).

## Done when
- [ ] Given a saved answer that used a tool, when the session is reopened, then the history message has `sources` equal to the `sources` event of the streamed turn, and the UI shows the Sources section (REQ-036).
- [ ] Given a saved answer that used no tool, when the session is reopened, then the message has no `sources` and the UI shows no Sources section.
- [ ] Given a session with two turns, when it is reopened, then each answer has only the sources of its own turn.
- [ ] Given a saved session whose answer has `sources`, when another user of the same tenant or a user of another tenant requests it, then the response is 404 and contains no `sources` (REQ-040 test, `@pytest.mark.req("REQ-040")`).
- [ ] Tests: pytest and Vitest; names contain REQ-036. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-036")`, or `REQ-036` in the Vitest title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_chat.py && cd ../frontend && npm test -- chat`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-299 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
