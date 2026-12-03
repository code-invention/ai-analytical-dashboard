# AIAD-302: Send the dashboard ID with chat messages and turn on propose_widget for dashboard chats

**Story:** AIAD-54 · **Requirement IDs:** REQ-042, REQ-043, REQ-035 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — The task adds an authorization check on a dashboard ID that the client sends, and it sends widget specs of that dashboard to the model provider (through `propose_widget` and `load_current`). It adds no migration and no config. Writes still go only through the approvals API of AIAD-176. The PR merges only after the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-301 (the agent builder and `app.state.chat_turns`). Only AIAD-301 PR A (`feat/AIAD-301-agent-composition-root`) is needed, but `promote` starts this task when the AIAD-301 item is `done`, that is, after PR B merges.
**Related:** AIAD-175 (`propose_widget`, done), AIAD-176 (approvals API, ready), AIAD-177 (proposal card in the chat, backlog). This task does not depend on them, and they do not depend on it. The full flow "AI proposes, user approves, widget appears" works when AIAD-301, AIAD-302, AIAD-176 and AIAD-177 are all done; the last of them runs the end-to-end check.
**Branch:** `feat/AIAD-302-chat-dashboard-id` off `development`
**ADRs:** ADR-006 (agent framework), ADR-003 (RLS)
**Requested by:** Tech Lead, 2026-12-03.

## Goal
A chat that the user opens from a dashboard sends that dashboard's ID with each message. When the ID is present and the user owns the dashboard, the agent turn has the `propose_widget` tool, so the agent can propose a widget for that dashboard and the SSE stream emits a `proposal` event. A chat without a dashboard ID works as before, without `propose_widget`.

## Context
- Today: `POST /api/chat/sessions/{id}/messages` takes `{ text }` only (`MessageBody` in `backend/src/aiad/api/chat.py`, `extra="forbid"`). The chat is the route `/chat` (`frontend/src/routes/chat.tsx`), reached from the shell link in `frontend/src/routes/__root.tsx`. No dashboard page opens it. `make_propose_widget(*, user_id, dashboard_id, load_current)` exists (AIAD-175, `backend/src/aiad/agent/tools/propose_widget.py`), but no turn binds it.
- Files to change:
  - Backend: `backend/src/aiad/api/chat.py` (`MessageBody.dashboard_id`, alias `dashboardId`, optional UUID; the access check; pass the ID to the turn factory), `backend/src/aiad/agent/compose.py` (from AIAD-301: bind `propose_widget` when the turn has a dashboard ID), `docs/api/openapi.yaml` (request body of `/api/chat/sessions/{sessionId}/messages`).
  - Frontend: `frontend/src/routes/dashboards/$id.tsx` (an "Ask AI about this dashboard" link to `/chat?dashboardId=<id>`), `frontend/src/routes/chat.tsx` (`validateSearch` for an optional UUID `dashboardId`), `frontend/src/features/chat/ChatPanel.tsx` and `useChatStream.ts` (send `dashboardId` in the body when set), `frontend/src/features/chat/strings.ts`.
  - Tests: `backend/tests/api/test_chat_wiring.py` (from AIAD-301) or `backend/tests/api/test_chat.py`; `frontend/src/features/chat/chat.test.tsx`; `frontend/e2e/chat.spec.ts` (mocked SSE).
- Interfaces:
  - `TurnFactory` in `aiad.api.chat`: today `Callable[[TenantContext], AbstractAsyncContextManager[Turn]]`. Add a keyword-only `dashboard_id: UUID | None = None`. PR #194 and the eval CLI call it without the keyword, so they keep working.
  - Access check: use `aiad.dashboards.service._find(session, who, dashboard_id)` (or a small public wrapper around it, for example `find_visible`) inside the request's `TenantSession`. It raises `NotFoundError` when the dashboard does not exist or is not visible to the user (map it to 404). It returns the row of an owned or a shared dashboard; bind `propose_widget` only when `row.own` is true. Do not use `_owned`: it raises `ReadOnlyError` for a dashboard that is shared but not owned (`dashboards/service.py`, `_owned`), so a shared read-only chat would fail instead of running without `propose_widget`. RLS already hides other tenants.
  - `load_current(widget_id)`: read the current widget spec of that dashboard with the same service (`_widget_json`); return `None` for a widget that is not on the dashboard.
  - `make_propose_widget(user_id=context.user_id, dashboard_id=str(dashboard_id), load_current=...)`. Pass it in the one `build_graph` call of the turn (AIAD-168 fixes the tool allowlist there).
- Requirement text: `docs/requirements.md` (`### REQ-042`, `### REQ-043`, `### REQ-035`).
- Design: `docs/architecture.md` §6 (agent tools, interrupt for approval). Design system: `project/project.yaml` → `design` (link style and tokens for the new link).
- Read first: `CLAUDE.md`, `project/project.yaml`, `docs/tasks/AIAD-301.md`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078).
- The dashboard ID is untrusted input: validate it as a UUID at the boundary. An ID of a dashboard that does not exist or is not visible to the user gives 404 "The dashboard does not exist." before the stream starts. A dashboard that is shared with the user read-only (not owned) runs the turn without `propose_widget`.
- `propose_widget` never writes to `app` tables (AIAD-175); do not add any write here.
- No new dependency. One PR into `development`, Conventional Commits, under 400 changed lines (expected: about 120 backend, about 80 frontend, about 180 tests). Tell the Orchestrator if it grows past that; a split by layer is possible because the API field is optional.

## Out of scope
- The approvals API and the apply step (AIAD-176), the proposal card with Approve and Reject (AIAD-177).
- A chat side panel inside the dashboard page: the link opens the existing `/chat` route.
- Changes to AIAD-176 or AIAD-177 items.

## Done when
- [ ] Given a chat opened from dashboard D that the user owns, when the user sends a message, then the request body has `dashboardId: D` and the turn's tool set contains `propose_widget` (REQ-042).
- [ ] Given a fake `ModelProvider` that calls `propose_widget` with a valid spec, when the turn runs through `/api/chat` with `dashboardId`, then the SSE stream has a `proposal` event before `done`, and no row in `app.widget` changed (REQ-042, REQ-043).
- [ ] Given a chat without `dashboardId`, when the user sends a message, then the turn has no `propose_widget` and works as before (REQ-035).
- [ ] Given a `dashboardId` of another user's private dashboard or another tenant, when the message is posted, then the API answers 404 and calls no model (REQ-043).
- [ ] Given a dashboard shared read-only with the user, when the message is posted, then the turn runs without `propose_widget`.
- [ ] Given an invalid `dashboardId`, when posted, then the API answers 422 with problem details.
- [ ] `docs/api/openapi.yaml` lists the optional `dashboardId` (UUID) in the request body.
- [ ] Tests: names contain the requirement IDs (`REQ-042`, `REQ-043`, `REQ-035`). Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_chat_wiring.py tests/api/test_chat.py && cd ../frontend && npm test -- chat && npx playwright test e2e/chat.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; merge checklist of the `code-host` skill green.
- [ ] Item AIAD-302 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
