---
key: AIAD-521
type: task
title: "AI chat builds dashboards: change sets, AI-query widgets, charts in
  answers, new chart types"
status: done
parent: AIAD-55
labels:
  - ai
  - backend
  - frontend
  - risk:high
estimate: L
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/445
---
Brief: [docs/tasks/AIAD-521.md](../../tasks/AIAD-521.md) · Requirements: REQ-024, REQ-035, REQ-037, REQ-042, REQ-043 · Risk: risk:high · Branch: `feat/chat-builds-dashboards`

## Goal
The AI chat builds dashboards. The Tech Lead decided on 2026-12-18: the chat builds from the Chat page (no chat panel on the dashboard page), a preview comes first and Apply saves, and a widget on a query of the AI is allowed when it shows a clear mark.

The Tech Lead built this directly with the main session on 2026-12-18, without the planner and the agent flow. This item and its brief were written after the build, for the review of PR #445. This is why the branch name has no key and the PR is far above 400 lines.

## Areas likely touched
- `backend/src/aiad/agent/` (tools `propose_changes`, `read_dashboards`, `show_chart`; prompt rules 13 and 14)
- `backend/src/aiad/dashboards/` (change set, apply, AI query, answer chart, widget spec), `backend/src/aiad/api/`
- `backend/migrations/versions/0064_proposal_change_set.py`, `0065_widget_ai_sql.py`
- `frontend/src/features/chat/`, `frontend/src/features/dashboards/`, `frontend/src/routes/dashboards/preview.tsx`, `frontend/src/widgets/EChart.tsx`
- `docs/api/openapi.yaml`, `docs/api/widget-spec.schema.json`, `docs/requirements.md`, `docs/architecture.md`, `docs/runbook.md`

## Acceptance checks
- Given a request to build or change a dashboard, when the agent calls `propose_changes`, then the chat shows a card with the steps, and the preview page shows the dashboard after the change set (REQ-042).
- Given a preview, when the user applies it, then the server writes every step or nothing, and refuses when the dashboard changed after the preview (REQ-043).
- Given a widget on an AI query, then it shows the mark "AI query, not an approved metric", its SQL passes the SQL checks at the proposal, at Apply and at each run, and the browser cannot set the SQL (REQ-037, REQ-042, REQ-043).
- Given a chart in an answer, when the user selects "Add to dashboard", then the server adds it from its own record and writes an audit row (REQ-035, REQ-043).
- Given a spec of type area or donut, or a bar with `options.stacked` or `options.horizontal`, then the dashboard and the chat render it (REQ-024).

## Dependencies

## Log
- 2026-12-18 (orchestrator): created
- 2026-12-18 (orchestrator): backlog -> in_progress
- 2026-12-18 (orchestrator): in_progress -> in_review
- 2026-12-18 (orchestrator): Review round 1 on PR #445 (REQUEST_CHANGES on 66978888): findings 5 to 10 fixed, two browser tests fixed, documents updated; ADR amendments in PR #446 (Tech Lead merges). Waiting for the Tech Lead: the sbom exception for the orjson advisory, the rule for Add to dashboard, the branch name and the PR size.
- 2026-12-18 (orchestrator): Review round 2 on PR #445 (REQUEST_CHANGES on 960926c7): the code findings of round 1 are closed. Minor finding fixed: the donut centre text and the name gap of the bar charts take their values from the theme module. Two blockers stay with the Tech Lead: the sbom check is red on the orjson advisory (no fixed version exists), and PR #446 with the ADR amendments must merge first.
- 2026-12-21 (main-session): Close (#445): Bot APPROVE on 5239c7cd, all CI jobs green on that head. PR #446 (ADR amendments) and PR #447 (orjson exception, ADR-018) are merged by the Tech Lead and are in the branch. The non-blocking findings of the review are on AIAD-524. After the merge: confirm the Dev deploy (migrations 0064 and 0065) and the first run of the evaluation set with the prompt rules 13 and 14; the Tech Lead builds one dashboard from the chat with the real model.
- 2026-12-21 (main-session): in_review -> done
