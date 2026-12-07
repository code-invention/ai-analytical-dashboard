---
key: AIAD-177
type: task
title: Show AI widget previews in the chat with approve and reject
status: in_review
parent: AIAD-54
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 2270
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/253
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
- AIAD-320
- AIAD-324

## Log
- 2026-11-10 (planner): created
- 2026-12-04 (planner): No dependency on AIAD-309, confirmed by TL (relayed by the main session, 2026-12-04): the card needs only the committed decision of AIAD-176 (the widget is applied, or not, before any resume). The resumed chat answer is not in this task's acceptance checks.
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): depends on AIAD-320, AIAD-324 (Tech Lead 2026-12-04: UI design tasks go first; AIAD-320 and AIAD-324 restyle the chat message and sources components first; build the proposal card with the AIAD-314 components); ready -> backlog until they are done
- 2026-12-04 (planner): ready -> backlog
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-07 (frontend-engineer): ready -> in_progress
- 2026-12-07 (frontend-engineer): in_progress -> in_review
