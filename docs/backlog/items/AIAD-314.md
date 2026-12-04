---
key: AIAD-314
type: task
title: "Add the shared UI components from the design system: card, stat card,
  badge, tabs, empty, error and loading states"
status: done
parent: AIAD-88
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2102
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/212
---
## Goal
The frontend has one set of design-system components that every page task uses: `Button` with all variants and states, `Card`, `StatCard`, `Badge`, `Tabs`, `SegmentedControl`, `EmptyState`, `ErrorState`, `Skeleton` and `Alert`. Today only a two-variant `Button` exists, and each page builds its own boxes, loading text and error text.

Brief: [docs/tasks/AIAD-314.md](../../tasks/AIAD-314.md) · Requirements: REQ-076 · Sprint: 2 · Branch: `feat/AIAD-314-ui-components`

## Areas likely touched
- Files to add: `frontend/src/components/ui/card.tsx`, `stat-card.tsx`, `badge.tsx`, `tabs.tsx`, `segmented-control.tsx`, `empty-state.tsx`, `error-state.tsx`, `skeleton.tsx`, `alert.tsx`, one `*.test.tsx` per component (or one `components.test.tsx`); change `frontend/src/components/ui/button.tsx` and its call sites only if the `default` alias is not enough; `frontend/src/index.css` only for the pulse keyframes and the reduced-motion rule.

## Acceptance checks
- Given each component, when it renders in Vitest, then jest-axe finds no violation, and the variant classes use only tokens (REQ-076).
- Given `Button loading`, when it renders, then it is disabled, has `aria-busy="true"` and keeps its accessible name.
- Given `ErrorState` with `onRetry`, when the user activates "Retry" by keyboard, then `onRetry` runs once.
- Given `prefers-reduced-motion: reduce`, when a `Skeleton` renders, then it has no animation (CSS rule in `index.css`, checked by a test that reads the rule).
- Given the existing pages, when the full test suite runs, then every existing test is green (the `Button` call sites are unchanged).

## Dependencies
- None.

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (planner): backlog -> ready (dependencies done)
- 2026-12-04: ready -> in_progress
- 2026-12-04: in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
