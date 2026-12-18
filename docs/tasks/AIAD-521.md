# AIAD-521: The AI chat builds dashboards

**Story:** AIAD-55 (and AIAD-54) · **Requirement IDs:** REQ-024, REQ-035, REQ-037, REQ-042, REQ-043 · **Labels:** ai, backend, frontend · **Estimate:** L
**Risk:** risk:high — two migrations, and SQL from the model runs for a saved widget.
**Depends on:** none
**Branch:** `feat/chat-builds-dashboards` off `development`

This brief was written after the build. The Tech Lead built the task directly with the main session on 2026-12-18, without the planner and the agent flow. The brief records the goal, the decisions and the checks for the review of PR #445. The branch name has no key, and the PR is far above 400 lines, for the same reason.

## Goal
A Management user builds and changes dashboards from the Chat page. Tech Lead decisions of 2026-12-18:
- No chat panel on the dashboard page. The chat stays the Chat page.
- A preview comes first: a card in the chat, then the dashboard page in preview mode. Apply saves. Nothing is saved without the OK of the user.
- When no approved metric fits, the AI may build a widget on its own read-only query. Such a widget shows the mark "AI query, not an approved metric".

The four steps:
1. Change sets. The tool `propose_changes` replaces `propose_widget`: 1 to 12 steps (add, change, remove, move) for one own dashboard or a new one. The tool `read_dashboards` gives the IDs. The page `/dashboards/preview/$proposalId` shows the result before Apply.
2. Widgets on an AI query. The spec holds the marker `query.ai_query`; the SQL is in `app.widget.ai_sql`.
3. Charts in answers. The tool `show_chart` shows a chart or a table below an answer. "Add to dashboard" puts it on a dashboard.
4. New chart types: `area`, `donut`, and the bar options `stacked` and `horizontal`.

## Constraints
- The agent has no write path. Only the API writes, as `aiad_app`, after the approval of the user who got the proposal (ADR-006).
- The SQL of a widget never comes from the browser. It passes the checks of `run_curated_sql` at the proposal, at Apply and at each run, and runs as `aiad_ai`, read-only, with the tenant and the roles of the user who looks at the widget (REQ-037, REQ-066).
- A dashboard holds at most 6 widgets on an AI query. A widget on an AI query shows at most 500 rows.
- Synthetic data only in tests (ADR-008). No SQL text and no row value in a log (REQ-070).
- ADR-006 and ADR-012 need an amendment for this task. `project/decisions/` is a Tech Lead merge path, so the amendments are a PR of their own, which the Tech Lead merges in person.

## Out of scope
- A chat panel on the dashboard page.
- An Undo of an applied change set.
- An area chart or a donut chart in the custom widget form.
- A drill-down from a donut chart.
- A run of the evaluation set with the real model for the prompt rules 13 and 14 and the new tool descriptions. It needs the AI key; it is open after the merge.

## Done when
- [x] Given a request to build or change a dashboard, when the agent calls `propose_changes`, then the chat shows a card with the steps, and nothing is saved (REQ-042).
- [x] Given a change set with several steps, when the user opens the preview, then the page shows the dashboard after the change set with a mark on each touched widget, read-only (REQ-042).
- [x] Given a preview, when the user applies it, then the server writes every step or nothing; it refuses another user, another hash, a second approval and a dashboard that changed after the preview (REQ-043).
- [x] Given a widget on an AI query, then it shows the mark and the query; its SQL passes the checks at the proposal, at Apply and at each run; the browser cannot set or change the SQL (REQ-037, REQ-042, REQ-043).
- [x] Given a chart in an answer, when the user selects "Add to dashboard", then the server adds the chart from its own record of the answer and writes one audit row (REQ-035, REQ-043, REQ-055).
- [x] Given a spec of type area or donut, or a bar with `options.stacked` or `options.horizontal`, then the dashboard and the chat render it; the AI tools refuse a donut on a ratio (REQ-024).
- [x] Given two writes to one dashboard at the same time, then the second waits for the first, so Apply and "Add to dashboard" check and write the same state (REQ-043).
- [x] Given a pending proposal of the kind before, when migration 0064 runs, then the proposal is closed with an audit row.
- [x] Coverage ≥ 80% on the changed lines; lint and types clean.
- [ ] CI green on the head of the PR.
- [ ] After the merge, on Dev: migrations 0064 and 0065 ran, and the Tech Lead builds one dashboard from the chat with the real model.
