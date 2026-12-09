---
key: AIAD-192
type: task
title: Add sort, filter, group and paging to table widgets with TanStack Table
status: done
parent: AIAD-37
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 3020
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/326
---
## Goal
Table widgets sort, filter, group and page client-side for small results and through the query API for large ones, and keep the global filters; an "Export CSV" button calls the export endpoint with the current state.

Brief: [docs/tasks/AIAD-192.md](../../tasks/AIAD-192.md) · Requirements: REQ-025, REQ-076 · Sprint: 3 · Branch: `feat/AIAD-192-table-widget-features`

## Areas likely touched
- `frontend/src/widgets/DataTable.tsx`, `DataTable.test.tsx`

## Acceptance checks
- Given a table, when I sort, filter, group or page, then it updates and keeps the global filters (REQ-025).
- Given only a keyboard, when I use the table controls, then all work (REQ-076).

## Dependencies
- AIAD-148
- AIAD-181

## Log
- 2026-11-10 (planner): created
- 2026-12-09: backlog -> in_progress
- 2026-12-09: in_progress -> in_review
- 2026-12-09 (frontend-engineer): Deferred (a): large results still sort, filter and page in the client, because WidgetQuery has no sort, filter or paging parameters. This needs a backend and contract task.
- 2026-12-09 (frontend-engineer): Deferred (b): the Export CSV button is built but hidden until AIAD-193 merges. The export contract takes only the query and the global filters, so the table's own filter, sort and group are not part of the file. REQ-025 AC 2 is open.
- 2026-12-09 (frontend-engineer): Size (c): the PR is about 540 lines: about 270 code lines and about 270 test lines (unit and e2e).
- 2026-12-09 (orchestrator): Follow-ups filed in PR #327: AIAD-436 shows the Export CSV button once AIAD-193 passes the table's filters; AIAD-437 and AIAD-438 add server-side sort, filter and paging for large tables. The Export CSV button stays hidden in this PR.
- 2026-12-09 (orchestrator): Size accepted by the Orchestrator: about 590 changed lines, over the 400-line aim. Most lines are tests; the shared keepPreviousData fix in useDashboardQuery.ts cannot be split out without leaving the table flicker.
- 2026-12-09 (orchestrator): PR #326 review (APPROVE on e332a78c), finding 2: the shared keepPreviousData shows the old result with no busy cue on every widget. Follow-up AIAD-440 (backlog, needs a brief from the planner).
- 2026-12-09 (orchestrator): in_review -> done
