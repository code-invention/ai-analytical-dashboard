---
key: AIAD-223
type: task
title: Write the user guide for Management users and Admins
status: done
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
- 2026-12-10 (orchestrator): Orchestrator decisions (PR #405 review 1, findings 9 and 10), under the standing instruction of the Tech Lead, not taken by the Tech Lead in person: (9) Done-when item 1 (walk-through on Staging) cannot run: no Staging stack exists, and agents have no role-based sign-in on Dev (Entra; no fake IdP, AIAD-450 open). The guide is checked against the code (routes, role checks, string files, openapi.yaml). The walk-through on Dev with Management-only, Admin-only and dual-role accounts goes to the Tech Lead as a check line, and again to AIAD-224 (UAT). (10) About 680 lines in one file accepted: one document, one logical change; a split into Management and Admin parts adds a review round without a gain for the reader.
- 2026-12-10 (orchestrator): Bot review APPROVE on bdecff45 (PR #405, review 3). Tech Lead check lines: accept a walk-through on Dev with Management-only, Admin-only and dual-role accounts in AIAD-224 (UAT) in place of the Staging walk-through (no Staging stack); follow-ups for the planner: a user picker in the share dialog (no screen lists user IDs), and the Home Management Overview card text names utilization, which is deferred.
- 2026-12-10 (orchestrator): in_review -> done
