---
key: AIAD-369
type: task
title: Add the dialog, stepper and toast components from design board 05
status: done
parent: AIAD-366
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 317
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/269
---
## Goal
The frontend has an accessible modal dialog, a step indicator and a toast, styled from board 05, for the connect dialog and later Admin screens.

Brief: [docs/tasks/AIAD-369.md](../../tasks/AIAD-369.md) · Requirements: REQ-089, REQ-076 · Risk: risk:low · Estimate: M · Sprint: 2 (rank 317) · Branch: `feat/AIAD-369-dialog-stepper-toast` · Approx. lines: 300 · Tokens: ≈0.9M

## Areas likely touched
- `frontend/src/components/ui/`
- `frontend/src/components/ui/dialog.tsx`
- `frontend/src/components/ui/stepper.tsx`
- `frontend/src/components/ui/toast.tsx`

## Acceptance checks
- Given an open dialog, when the user presses Escape, then `onRequestClose` runs; when the dialog closes, then the focus is on the opener again (REQ-076).
- Given a stepper on step 2 of 4, then the text "Step 2 of 4: <name>" is present and only step 2 has `aria-current="step"` (REQ-089).
- Given an error toast, then it has `role="alert"` and stays until closed; a success toast has `role="status"` and hides after 8 s unless hovered or focused (REQ-076).
- End-to-end check: `cd frontend && npm test -- src/components/ui`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): backlog -> ready
- 2026-12-07: ready -> in_progress
- 2026-12-07: in_progress -> in_review
- 2026-12-07 (orchestrator): Orchestrator accepts PR size overrun (~490 lines, ~210 tests)
- 2026-12-07 (orchestrator): in_review -> done
