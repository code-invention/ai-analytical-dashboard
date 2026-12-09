---
key: AIAD-210
type: task
title: Add the weekly freshness report from app.sync_run
status: done
parent: AIAD-87
labels:
  - backend
  - risk:low
  - sprint-3
estimate: S
rank: 3200
---
## Goal
`aiad freshness-report --week <iso-week>` computes per tenant and polled source the share of hours with a successful sync under 60 minutes old and the age of deletions; it exits 1 under 95%.

Brief: [docs/tasks/AIAD-210.md](../../tasks/AIAD-210.md) · Requirements: REQ-075, REQ-009 · Sprint: 3 · Branch: `feat/AIAD-210-weekly-freshness-report`

## Areas likely touched
- `backend/src/aiad/sync/freshness_report.py`, `backend/src/aiad/cli.py`
- `backend/tests/sync/test_freshness_report.py`

## Acceptance checks
- Given a week of synthetic run logs with 6 stale hours of 168, when the report runs, then it shows 96.4% and exits 0 (REQ-075).

## Dependencies
- AIAD-138
- AIAD-154

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review (PR #350)
- 2026-12-09 (orchestrator): in_review -> done
