---
key: AIAD-464
type: task
title: "Widget updating cue: one dashboard-level announcement instead of a
  status region per widget; confirm the 24 px header strip against the boards"
status: backlog
parent: AIAD-37
labels:
  - frontend
  - risk:low
estimate: S
---
## Goal
Two findings of the PR #375 review (AIAD-440, APPROVE on 2e44d2f5):
1. Finding 1 (accessibility, REQ-076): the cue is a `role="status"` region that is added already filled inside a `<section aria-busy="true">` (`frontend/src/widgets/WidgetRenderer.tsx` line 59). A screen reader can hold back changes inside a busy region until it is no longer busy, and then the status element is gone. When the message is heard, N widgets give N identical "Updating…" messages, and none names its widget. Drop `role="status"` from the cue of each widget. If the update must be announced, add one persistent polite live region at dashboard level that speaks once per filter change.
2. Finding 2 (design nit, also a `Tech Lead check:` line of the review): with `hideTitle`, `min-h-6` always applies (`WidgetRenderer.tsx` line 50). KPI and table widgets on a dashboard get an empty header strip of about 24 px, also when nothing updates. Compare it with the loading-state boards 05 and 06. If the boards do not show the strip, place the cue absolutely in the top-right corner of the widget (no gap and no layout shift), or record the gap.

Source: PR #375 review, findings 1 and 2. Requirements: REQ-076, REQ-024 · Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- `frontend/src/widgets/WidgetRenderer.tsx`, `WidgetRenderer.test.tsx`
- the dashboard page that holds the widgets (one live region), `frontend/src/strings.ts`

## Acceptance checks
- Given a filter change on a dashboard with several widgets, then a screen reader hears at most one update message (REQ-076).
- Given a dashboard KPI or table widget that does not update, then its header shows no empty strip, or the boards show that strip (REQ-024).

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #375 review (findings 1 and 2)
