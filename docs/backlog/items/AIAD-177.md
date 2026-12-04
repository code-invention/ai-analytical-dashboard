---
key: AIAD-177
type: task
title: Show AI widget previews in the chat with approve and reject
status: ready
parent: AIAD-54
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 2270
---
## Goal
A `proposal` event renders the proposed widget (and the current one for a change) with the `WidgetRenderer`, plus keyboard-accessible "Approve" and "Reject" buttons; after approval the dashboard shows the widget.

Brief: [docs/tasks/AIAD-177.md](../../tasks/AIAD-177.md) · Requirements: REQ-042, REQ-043, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-177-widget-preview-approval-ui`

## Areas likely touched
- `frontend/src/features/chat/ProposalCard.tsx`, `ProposalCard.test.tsx`

## Acceptance checks
- Given a change proposal, when shown, then current and proposed widgets appear side by side (REQ-042).
- Given "Reject", when selected, then the dashboard is unchanged (REQ-043).

## Dependencies
- AIAD-176
- AIAD-170

## Log
- 2026-11-10 (planner): created
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
