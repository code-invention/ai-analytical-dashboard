---
key: AIAD-317
type: task
title: "Restyle the Dashboards list page: page header, tabs, dashboard cards and
  a create dialog"
status: done
parent: AIAD-45
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 2111
---
## Goal
The Dashboards page has a page header with a "New dashboard" primary action that opens a dialog, underline tabs "My dashboards" and "Shared with me" with counts, and a grid of dashboard cards. Today it is a bare title input, a button and two plain lists.

Brief: [docs/tasks/AIAD-317.md](../../tasks/AIAD-317.md) · Requirements: REQ-033, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-317-dashboards-list-ui`

## Areas likely touched
- `frontend/src/routes/dashboards/index.tsx`, `frontend/src/features/dashboards/strings.ts` (new strings go here, not to `src/strings.ts`), the tests that cover this page (`frontend/src/features/dashboards/personal-dashboards.test.tsx`, `dashboards.test.tsx`), new `frontend/e2e/screens/aiad-317.spec.ts`.

## Acceptance checks
- Given my own and shared dashboards, when the page opens, then the tabs show the counts and each tab lists its dashboards as cards with title, and "View only" or "Prebuilt" badges where they apply (REQ-033).
- Given the "New dashboard" dialog, when I enter a title and press "Create dashboard", then the dashboard is created and I land on it; with an empty title the field shows an error and focus stays in the dialog; Esc closes the dialog and focus returns to the trigger (REQ-033, REQ-076).
- Given no dashboards, when the tab opens, then it shows the empty state with its action; given a failed list call, then the error state with "Retry" shows.

## Dependencies
- AIAD-313
- AIAD-314

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): brief updated: board screenshot files in docs/design/boards/ for the screenshot check (Tech Lead, docs/plan.md §13)
- 2026-12-04: ready -> in_progress
- 2026-12-04: in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
