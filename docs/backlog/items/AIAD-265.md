---
key: AIAD-265
type: story
title: Widen the MOCO sync scope (placeholder until Management widens it)
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
---
Placeholder for the wider MOCO scope. Management decided on 2026-11-30 (input through the Tech Lead) to sync only MOCO users, absences and time entries for now. The scope widens later in the project.

This story stays in `backlog` until Management widens the scope. Tasks that need the excluded MOCO areas or the deferred metrics (utilization, budget burn, revenue, revenue forecast, project margin, unbilled hours) list this story in their `## Dependencies`, so `promote` cannot move them to `ready`. `promote` only moves tasks, never this story.

## Acceptance criteria
- Given a Management decision that widens the MOCO scope, when the planner re-plans, then this story gets the new scope, the area config change (AIAD-267 CLI), and the parked tasks are re-checked and unblocked.

## Notes
- Excluded areas: employments, clients and companies, contacts, projects, tasks, planning, deals and offers, invoices, planned billing, expenses and purchases, internal cost rates (REQ-003).
- Deferred requirement parts: REQ-016, REQ-017, REQ-019, REQ-029, REQ-030, REQ-031, REQ-032, REQ-053 ("Deferred: MOCO scope (Management, 2026-11-30)" in docs/requirements.md).
- Parked tasks that depend on this story: AIAD-141.
- Switching an area off stops the fetch and deletes nothing; the reconciliation does not touch earlier records of an off area (Tech Lead 2026-11-30, OQ-47b). The project needs all MOCO data later, so there is no purge task for off areas (the purge task is deleted). When the scope widens, a backfill of the area (manual sync trigger, AIAD-137) fills the gap, and the idempotent raw upsert updates the earlier records.
- Do not move this story to `done` before the scope widens.

## Log
- 2026-11-30 (planner): created
- 2026-11-30 (planner): OQ-47b decided (Tech Lead 2026-11-30): off stops the fetch and deletes nothing; the purge task deleted, not parked here (its key AIAD-269 now names the since task).
