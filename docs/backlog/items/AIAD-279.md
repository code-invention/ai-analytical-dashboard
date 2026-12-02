---
key: AIAD-279
type: task
title: "Apply the Code Invention design tokens: theme module, fonts and
  token-based colours in existing components"
status: done
parent: AIAD-88
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2051
pr: "147"
---
## Goal
Map the Code Invention design tokens into one theme module (`frontend/src/index.css`), self-host the design fonts, and replace the hard-coded colours and the default Tailwind palette in the existing components. Every later UI task then builds only with token utilities.

Brief: [docs/tasks/AIAD-279.md](../../tasks/AIAD-279.md) · Requirements: REQ-076 · Sprint: 2 · Branch: `feat/AIAD-279-design-tokens-theme`

## Areas likely touched
- `frontend/src/index.css`, `frontend/src/lib/theme.ts`, `frontend/src/design-tokens.test.ts`
- `frontend/src/components/ui/button.tsx`, `frontend/src/widgets/EChart.tsx`, the components with palette classes

## Acceptance checks
- Given the source files, when the guard test runs, then it finds no raw colour, font-family literal, arbitrary px value or default palette class (REQ-076).
- Given the theme, when the chart colours load, then all six have at least 3:1 contrast on `bg-surface`; `chart-6` uses `neutral-500` (Tech Lead, 2026-12-01).

## Dependencies

## Log
- 2026-12-01 (planner): created
- 2026-12-01 (planner): Created before the Sprint 2 frontend tasks (Tech Lead 2026-12-01). chart-6 uses neutral-500, not neutral-400, for the REQ-076 3:1 check (Tech Lead decision).
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_progress
- 2026-12-02: in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
- 2026-12-02 (orchestrator): Screenshot item of Done-when waived by the Tech Lead on 2026-12-02 (Dev was unreachable; local screenshots show only the account error state).
