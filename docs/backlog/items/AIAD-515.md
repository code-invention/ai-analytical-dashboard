---
key: AIAD-515
type: task
title: "Asana: never-store compliance test and overview counts test"
status: done
parent: AIAD-488
labels:
  - backend
  - test
  - risk:low
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/437
---
## Goal
Two test gaps of the Asana source. `backend/tests/compliance/test_never_store.py` does not cover Asana, and the overview counts test of Asana asserts an empty result only. Found by the second review of PR 432 (non-blocking findings 3 and 4).

## Areas likely touched
- `backend/tests/compliance/test_never_store.py`, `backend/tests/admin/` (the overview counts of Asana).

## Acceptance checks
- Given the never-store test, then it covers the Asana raw payloads: no field outside the allow-list of the Asana connector is stored (REQ-077).
- Given a tenant with synthetic Asana projects and tasks, then the overview counts of Asana have the expected numbers, not only an empty object.

## Dependencies
- AIAD-496, AIAD-498 (done).

## Log
- 2026-12-17 (orchestrator): created
- 2026-12-17 (orchestrator): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): in_review -> done
