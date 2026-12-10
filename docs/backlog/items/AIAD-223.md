---
key: AIAD-223
type: task
title: Write the user guide for Management users and Admins
status: in_review
parent: AIAD-77
labels:
  - docs
  - risk:low
  - sprint-3
estimate: S
rank: 3330
pr: "405"
---
## Goal
`docs/user-guide.md` explains dashboards, filters, drill-down, Client 360, chat and sources, AI widget approval, uploads, metric approval, and the Admin screens.

Brief: [docs/tasks/AIAD-223.md](../../tasks/AIAD-223.md) · Requirements: REQ-065 · Sprint: 3 · Branch: `docs/AIAD-223-user-guide`

## Areas likely touched
- `docs/user-guide.md`

## Acceptance checks
- Given the guide, when a Management user follows it on Staging, then each described function exists (REQ-065).

## Dependencies
- AIAD-199
- AIAD-177
- AIAD-206

## Log
- 2026-11-10 (planner): created
- 2026-12-10 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-10 (tech-writer): ready -> in_progress
- 2026-12-10 (orchestrator): in_progress -> in_review
- 2026-12-10 (orchestrator): Orchestrator: written by the tech-writer, committed and opened as PR #405 by the main session. Open points (also in the PR body): share dialog needs a user ID with no screen that lists IDs; Home card text names utilization although it is deferred (app text fix); some labels checked in string files only; Delivery health rule not described (AIAD-228 open); chart drill-down not run in a browser; AIAD-212, 228, 200 need a guide update when they merge; Staging acceptance check open (no Staging stack yet). Decision: about 660 lines in one file accepted (one document).
