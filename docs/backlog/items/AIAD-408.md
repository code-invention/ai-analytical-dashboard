---
key: AIAD-408
type: task
title: Move the TeamOS projects of Client 360 into a full-width Projects section
  and reduce the TeamOS card to a summary
status: done
parent: AIAD-42
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2905.81
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/292
---
## Goal
Client 360 shows the TeamOS projects of a client in a full-width "Projects" section below the hours chart, one card per project, and the TeamOS card in the 1/3 column shows a summary: the project count and the count per status.

Brief: [docs/tasks/AIAD-408.md](../../tasks/AIAD-408.md) · Requirements: REQ-030, REQ-076 · Risk: risk:low · Estimate: M · Sprint: 2 (rank 2905.81, Tech Lead 2026-12-08, main session) · Branch: `feat/AIAD-408-client360-projects-section` · Approx. lines: 220 · Tokens: ≈1.3M · Design spec: `docs/design/client360-projects.md`

## Areas likely touched
- `frontend/src/features/client360/` (`Client360View.tsx`, new `ProjectsSection.tsx`, `strings.ts`, `client360.test.tsx`)
- `frontend/e2e/a11y.spec.ts`, `frontend/e2e/screens/aiad-408.spec.ts`

## Acceptance checks
- Given a client with two TeamOS projects, when Client 360 opens, then the Projects section below the hours chart has one card per project with name, status and edited date, and the project name links to the project page (REQ-030).
- Given the same client, then the TeamOS card shows "2 projects", one row per status with its count, and the link "See all projects" to the Projects section, and no project list (REQ-030).
- Given a linked client without projects, or an unlinked client, then the TeamOS card keeps the AIAD-396 texts and the page has no Projects section (REQ-030).
- Client 360 passes the axe-core suite of AIAD-187 (Chromium and Firefox) with 0 serious or critical violations, and a keyboard-only walk reaches the "See all projects" link and every project link in page order (REQ-076).
- Screenshots at 1280×800 and 1536×900 match board 08 A and the design spec, no waiver.
- End-to-end check: `cd frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts e2e/screens/aiad-408.spec.ts`

## Dependencies
- AIAD-396

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): Tech Lead 2026-12-08 (main session): full TeamOS project details in sprint 2, in a full-width Projects section; this task moves the layout first, so AIAD-397 stays under 400 lines
- 2026-12-08 (planner): backlog -> ready (dependencies done)
- 2026-12-08 (planner): axe browsers and the "See all projects" link in the keyboard walk (PR #287 review finding 8)
- 2026-12-08 (frontend-engineer): ready -> in_progress
- 2026-12-08 (frontend-engineer): in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
