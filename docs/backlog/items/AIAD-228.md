---
key: AIAD-228
type: task
title: Show at-risk flags with rule texts and the thresholds settings screen
status: done
parent: AIAD-44
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: S
rank: 3380
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/415
---
## Goal
The Management Overview and Client 360 show an "At risk" badge with the triggered rules in text; a settings screen edits the thresholds (margin targets are deferred).

Brief: [docs/tasks/AIAD-228.md](../../tasks/AIAD-228.md) · Requirements: REQ-032, REQ-076 · Sprint: 3 · Branch: `feat/AIAD-228-at-risk-flags-settings`

## Areas likely touched
- `frontend/src/features/risk/*`, `frontend/src/routes/settings/risk.tsx`
- tests next to the components

## Acceptance checks
- Given a flagged project, when shown, then the badge names the rules in text (REQ-032).
- Given a changed Jira rule threshold, when Client 360 opens, then the "at risk" word in the delivery health stat card uses the thresholds from `GET /api/settings/risk-thresholds` (or the flags of `GET /api/projects/at-risk`), not fixed values in the frontend (REQ-032).

## Dependencies
- AIAD-227
- AIAD-184
- AIAD-183

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-228.md.
- 2026-12-04 (planner): brief updated: replace the fixed REQ-032 thresholds of the Client 360 "at risk" word (AIAD-318) with the thresholds API (Tech Lead decision 2026-12-04, relayed by the Orchestrator; docs/plan.md §13)
- 2026-12-09 (planner): brief names the design boards and the accessibility rule under Constraints (sprint-3 planning)
- 2026-12-10 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-15 (orchestrator): ready -> in_progress
- 2026-12-15 (frontend-engineer): in_progress -> in_review
- 2026-12-15: Follow-ups for the planner (PR #415 review, all non-blocking): the Overview says that no project is at risk also when the tenant has no Jira; a nav test for a user without the Management role; Retry on the Client 360 flags error. Size over 400 lines accepted by the orchestrator: one feature, about half tests.
- 2026-12-15: in_review -> done
