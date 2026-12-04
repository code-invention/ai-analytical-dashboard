---
key: AIAD-322
type: task
title: "Restyle the dashboard detail page: page header, toolbar, filter bar and
  widget frames"
status: done
parent: AIAD-38
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2122
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/228
---
## Goal
A dashboard page has a page header (title, freshness meta, actions Share, Add widget, Ask AI), a filter toolbar card (date range as a segmented control plus custom dates, client filter, Apply and Clear), and widgets in design-system cards with a quiet header and an "Arrange" mode for the layout controls. Today the page shows plain buttons, a plain filter form and eight arrow buttons on every widget.

Brief: [docs/tasks/AIAD-322.md](../../tasks/AIAD-322.md) · Requirements: REQ-026, REQ-027, REQ-033, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-322-dashboard-detail-ui`

## Areas likely touched
- `frontend/src/routes/dashboards/$id.tsx`, `frontend/src/features/dashboards/DashboardGrid.tsx`, `WidgetFrame.tsx`, `FilterBar.tsx`, `Dialog.tsx`, `ShareDialog.tsx`/`AddWidgetDialog.tsx` (styles only), `frontend/src/features/dashboards/strings.ts`, `frontend/src/strings.ts` (`gridStrings`/`dashboardStrings` only), tests `frontend/src/routes/dashboards/*.test.tsx`, `frontend/src/features/dashboards/FilterBar.test.tsx`, `frontend/e2e/grid.spec.ts` (only if the "Arrange" toggle must be pressed first), new `frontend/e2e/screens/aiad-322.spec.ts`.

## Acceptance checks
- Given an editable dashboard, when it opens, then the page header shows title, breadcrumbs and the actions Ask AI, Share and Add widget, and the widgets show no layout buttons (REQ-033).
- Given "Arrange" pressed, when the user moves a widget with the keyboard buttons, then the layout changes and saves as today (REQ-026, existing grid tests green).
- Given the preset "90 days", when the user presses Apply, then `onChange` receives the same range object as the old date inputs would give (REQ-027).
- Given a view-only dashboard, when it opens, then there is no Share, Add widget or Arrange control.

## Dependencies
- AIAD-313
- AIAD-314
- AIAD-317

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (planner): brief updated: board screenshot files in docs/design/boards/ for the screenshot check (Tech Lead, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
