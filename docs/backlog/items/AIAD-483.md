---
key: AIAD-483
type: bug
title: Chat answer with a widget blanks the whole app when the API returns
  columns as objects
status: done
parent: AIAD-47
labels:
  - frontend
  - risk:low
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/419
---
Environment: neither Dev nor Staging; local build of commit 8d9749f8 (`vite preview`, mocked API, synthetic data); found by the manual check AIAD-220 (AI agent, scripted key presses, no screen reader). Browsers: Chrome 158, Edge 159, Firefox 159.

## Steps to reproduce
1. Open `/chat` and select a conversation.
2. Send a question. The mocked stream ends with a `widget` event (type `table`) after the answer text. The mocked `POST /api/query` returns the shape of the OpenAPI schema `QueryResult`: `columns: [{ name, type }]`.
3. Watch the page.
Reproduced twice in Chrome (console: Minified React error #31, "object with keys {name}"), and in Edge and Firefox (answer with a widget and answer with a proposal, one run each; the page body is blank). A fix is in progress on its own PR (`fix/AIAD-483-chat-widget-columns`); this item describes commit 8d9749f8. A proposal card renders the same widget and fails in the same way.

## Expected / Actual
Expected: the widget renders as a table or chart in the answer, as on the dashboards.
Actual: the whole app unmounts and the page is blank until a reload. `ChatWidget` passes the first result straight to `WidgetRenderer`, which expects `columns: string[]`. `useDashboardQuery` maps `columns` with `c.name`; `ChatWidget` does not. (`useTablePage` is not affected: it reads only the rows.) The real backend returns this shape on every query: `backend/src/aiad/api/query.py` sends `c.columns`, a list of objects with `name`. `frontend/e2e/chat.spec.ts` mocks string columns, so no test sees it. Code: `frontend/src/features/chat/ChatWidget.tsx`; contract: `docs/api/openapi.yaml` (QueryResult).

Severity: critical (every chat answer with a widget fails against the real backend, which breaks a Must criterion of REQ-035; a chat answer with a widget or a widget proposal blanks the page; no workaround except a reload and a question without a widget)

Linked story: AIAD-47, requirements: REQ-035, REQ-042, REQ-076

## Log
- 2026-12-15 (qa-engineer): created
- 2026-12-15: PR #418 review: parent changed to AIAD-47 (main requirement REQ-035), severity raised from major to critical.
- 2026-12-15: backlog -> in_progress
- 2026-12-15: Tech Lead 2026-12-15 (main session): fix it now. Brief added: docs/tasks/AIAD-483.md. Root cause: ChatWidget passed the API result to the renderer without the conversion that the dashboards use; both now use frontend/src/widgets/query-result.ts.
- 2026-12-15: in_progress -> in_review
- 2026-12-15: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/419
- 2026-12-15: in_review -> done
