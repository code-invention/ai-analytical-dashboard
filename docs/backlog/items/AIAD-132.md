---
key: AIAD-132
type: task
title: Sync MOCO people, contracts, absences and time entries
status: done
parent: AIAD-15
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1290
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/110
---
## Goal
The MOCO connector implements the contract for users (name, email, team, active), employment contracts (target hours), absences (dates + "absent" only) and time entries (date, hours, billable, project, task, person), with backfill and incremental, mapping into `core`.

Brief: [docs/tasks/AIAD-132.md](../../tasks/AIAD-132.md) · Requirements: REQ-003, REQ-077, REQ-007, REQ-008 · Sprint: 1 · Branch: `feat/AIAD-132-moco-people-time`

## Areas likely touched
- `backend/src/aiad/connectors/moco/connector.py`, `moco/mapping.py`
- `backend/tests/connectors/moco/test_people_time.py`, `backend/tests/connectors/moco/fixtures/*.json` (synthetic)

## Acceptance checks
- Given a synthetic MOCO payload with IBAN, birthday, address, salary, absence type and description, when the sync runs, then none appears in `raw`, `core` or the logs (REQ-003, REQ-077).
- Given an absence, when synced, then `core.absence` stores only person, dates and "absent".

## Dependencies
- AIAD-130
- AIAD-117

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): From AIAD-130 (PR #89): SourceClient raises RateLimitedError after MAX_RETRIES 429 answers; treat it as 'retry later' and never fail the run (REQ-011). Share one RequestBudget per (tenant, source) across backfill and incremental, built with budget_for(settings, ...).
- 2026-11-26 (orchestrator): Tech Lead 2026-11-26: AIAD-102 removed from the dependencies; code and tests use synthetic fixtures. The first real sync on Dev needs AIAD-102.
- 2026-11-26 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-26: ready -> in_progress
- 2026-11-26 (orchestrator): in_progress -> in_review
- 2026-11-26 (orchestrator): Tech Lead decision 2026-11-26: the PR size (+979 lines) is accepted. Updated 2026-11-27: the Tech Lead accepts the final size of about +1,243 lines.
- 2026-11-26 (orchestrator): Tech Lead decision 2026-11-26: the fixed 35-day `updated_after` incremental window is accepted for now. An outage longer than 35 days can miss edits, which is the remainder of REQ-008 AC2. A contract change (the sync core passes the last successful incremental run time to `incremental()`) follows as a separate item in the next sprint.
- 2026-11-27 (orchestrator): in_review -> done
- 2026-11-27 (orchestrator): Follow-ups for the planner (Tech Lead decisions 2026-11-26/27, non-blocking review findings): (vii) keep archived MOCO users only while retained records reference them (OQ-34), risk:high; (viii) store half-day absences (am/pm) without the absence type, schema change plus PII inventory update, risk:high; (ix) key core.team on the MOCO unit id so a unit rename does not create a second team, risk:medium; (iii) the MOCO sync run must call map_deferred_time_entries once per run; (i) the watermark contract for incremental sync.
