---
key: AIAD-415
type: task
title: "Improve the Data sources cards: badge icon test, screen reader labels
  and a busy Try again"
status: backlog
parent: AIAD-365
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: S
rank: 2913
---
## Goal
The badge test proves an icon inside each card badge. The screen reader labels of a card come from `strings.ts`, and a screen reader hears "Last sync" once. "Try again" shows a busy state while the page loads again.

Brief: [docs/tasks/AIAD-415.md](../../tasks/AIAD-415.md) · Requirements: REQ-088, REQ-076 · Risk: risk:low · Estimate: S · Sprint: not planned (rank 2913) · Branch: `fix/AIAD-415-data-sources-card-a11y` · Approx. lines: 130 · Tokens: ≈0.6M

Source: PR #289 review (head b019301), findings 3, 4 and 5.

## Areas likely touched
- `frontend/src/features/data-sources/SourceCard.tsx`, `DataSources.tsx`, `strings.ts`, `data-sources.test.tsx`
- `frontend/src/components/ui/error-state.tsx` (an optional busy prop)

## Acceptance checks
- Given the overview fixtures, then each card badge holds one icon next to its text (REQ-088, REQ-076).
- Given a connected card, then its accessible text holds "Last sync" once (REQ-076).
- Given the error state, when the user selects "Try again", then the button is busy and disabled until the request ends (REQ-088).
- Screenshots of the busy state at 1280 px and at 200% zoom next to board 10 (template C).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources src/components/ui`

## Dependencies
- AIAD-410

## Log
- 2026-12-08 (planner): created
- 2026-12-09 (planner): label sprint-3 added as a proposal of the sprint-3 planning (docs/plan.md counted it in sprint 3); the Tech Lead decides
