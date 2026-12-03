---
key: AIAD-183
type: task
title: Build the Client 360 page
status: done
parent: AIAD-42
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2330
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/195
---
## Goal
The page `/clients/{id}` shows all Client 360 sections with the `WidgetRenderer`, "no linked record" notes and links to the source records.

Brief: [docs/tasks/AIAD-183.md](../../tasks/AIAD-183.md) · Requirements: REQ-030, REQ-071, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-183-client-360-page`

## Areas likely touched
- `frontend/src/routes/clients/$id.tsx`, `frontend/src/features/client360/*`
- tests next to the components

## Acceptance checks
- Given a client, when opened, then every section renders or says "no linked record" (REQ-030).
- Given the page, when axe-core runs, then no serious or critical violation.

## Dependencies
- AIAD-279
- AIAD-182
- AIAD-148

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (planner): Depends on AIAD-279 (design tokens theme), so this task builds on the token theme (Tech Lead 2026-12-01).
- 2026-12-03 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-03 (frontend-engineer): ready -> in_progress
- 2026-12-03 (frontend-engineer): in_progress -> in_review
- 2026-12-03 (frontend-engineer): Out of scope (review of PR #195, finding 5): source records are listed but not clickable; the /api/clients/{id}/360 contract returns no source URL. Clickable deep links need an API follow-up.
- 2026-12-03 (orchestrator): in_review -> done
