---
key: AIAD-319
type: task
title: Restyle the Metrics page as a catalog table with status badges and a
  detail panel
status: done
parent: AIAD-32
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2113
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/222
---
## Goal
The Metrics page is a dense catalog like the admin template: a page header with the metric count, a table of metrics (name, key in mono, version in mono, status badge "Approved" or "Draft", approved by and date), and a detail card for the selected metric with its definition and the approve and add-draft actions. Today it is a plain heading and list.

Brief: [docs/tasks/AIAD-319.md](../../tasks/AIAD-319.md) · Requirements: REQ-019, REQ-020, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-319-metrics-ui`

## Areas likely touched
- `frontend/src/features/metrics/MetricsScreen.tsx` (split into `MetricTable.tsx` and `MetricDetail.tsx` in the same folder if useful), new `frontend/src/features/metrics/strings.ts` for new strings, `frontend/src/features/metrics/metrics.test.tsx`, new `frontend/e2e/screens/aiad-319.spec.ts`.

## Acceptance checks
- Given approved and draft metrics, when the page opens, then the table lists each metric with key, version, status badge and approval date, and the filter chips narrow the list (REQ-019).
- Given a Management user, when they select a draft metric and press "Approve version", then the existing approve call runs and the badge changes to "Approved" (REQ-020); a non-Management user sees no actions (existing rule).
- Given only a keyboard, when the user moves through the table and selects a row, then focus is visible and the detail card updates (REQ-076).

## Dependencies
- AIAD-313
- AIAD-314

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): brief updated: board screenshot files in docs/design/boards/ for the screenshot check (Tech Lead, docs/plan.md §13)
- 2026-12-04 (frontend-engineer): ready -> in_review
- 2026-12-04 (orchestrator): in_review -> done
