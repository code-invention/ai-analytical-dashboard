---
key: AIAD-524
type: task
title: "Follow-ups of the PR 445 review: a second Add to dashboard, chart layout
  numbers in the theme, requirement IDs of the brief"
status: backlog
labels:
  - backend
  - frontend
  - risk:low
estimate: S
---
## Goal
The non-blocking findings of the last reviews of PR #445 and PR #446 are closed. None of them held the merge (review of `5239c7cd`, 2026-12-21).

## Areas likely touched
- `backend/src/aiad/dashboards/answer_chart.py`, `backend/tests/` ("Add to dashboard")
- `frontend/src/widgets/EChart.tsx`, `frontend/src/lib/theme.ts`
- `docs/tasks/AIAD-521.md`
- `project/decisions/adr-006-ai-agent-framework.md` (Tech Lead merge path: a PR of its own)

## Acceptance checks
- Given a chart that the user added to a dashboard, when the same request arrives a second time (a retry or a replay), then the server adds no second widget and no second audit row. Or the runbook describes that a repeated request adds the chart again, if the Tech Lead prefers that.
- The layout numbers of the donut and of the axis name in `EChart.tsx` (`DONUT_NARROW`, `DONUT_LEGEND_ROW`, `NAME_WIDTH`, `NAME_GAP` and the bare numbers near them) come from `frontend/src/lib/theme.ts`, or the design tokens confirm them.
- The line "Requirement IDs" of `docs/tasks/AIAD-521.md` also names REQ-033 and REQ-055, and the box "CI green on the head of the PR" is checked.
- ADR-006, Amendment 2026-12-18: the lock sentence says "every other write to the widgets of an existing dashboard of a user", because the copy of a dashboard and the prebuilt seed hold no lock (review of PR #446, finding 4).

## Dependencies
- AIAD-521

## Log
- 2026-12-21 (main-session): created
