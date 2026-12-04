---
key: AIAD-337
type: task
title: "Fix the flaky E2E grid test: the mouse drags land on the grid snap threshold"
status: done
parent: AIAD-38
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 2127
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/238
---
## Goal
Fix the flaky E2E test `frontend/e2e/grid.spec.ts:81` "[REQ-026] [REQ-076] keyboard alone moves and resizes a widget and saves the same layout as the mouse" (Chromium) at its root cause, with no retry. Risk: risk:low. Estimate: S.

Environment: CI run 47370629024, commit e4d6570 (docs-only push, PR #232); passed on a490554 and 74776f7 with the same frontend code.

Steps to reproduce: `cd frontend && npx playwright test e2e/grid.spec.ts --project=chromium --repeat-each=30`.

Expected / Actual: the mouse path saves `{x: 1, y: 0, w: 4, h: 4}` like the keyboard path / it saved `h: 3`, and the 5 s poll at line 122 timed out.

Severity: major (a red CI blocks unrelated merges).

Likely cause (to confirm in the task): the resize drag is +52 px, exactly half of one row step (row height 80 px + gutter 24 px = 104 px), so react-grid-layout's rounding decides between 3 and 4 rows; the move drag is only 5 px past half a column. Fix: measure the steps from the DOM and drag about 0.75 of a step.

Brief: [docs/tasks/AIAD-337.md](../../tasks/AIAD-337.md) · Requirements: REQ-026, REQ-076 · Sprint: 2

## Areas likely touched
- `frontend/e2e/grid.spec.ts` only (AIAD-338 must not edit it).

## Acceptance checks
- The PR states the confirmed root cause with the measured row step and drag deltas.
- Given the fixed spec, when it runs 30 times on Chromium and on Firefox, then all runs pass (REQ-026, REQ-076).
- No retry, no longer timeout and no fixed sleep is added.
- End-to-end check: `cd frontend && npx playwright test e2e/grid.spec.ts --repeat-each=30`

## Dependencies
- None.

## Log
- 2026-12-04 (planner): created
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
