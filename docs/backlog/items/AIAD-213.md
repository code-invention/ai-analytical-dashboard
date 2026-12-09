---
key: AIAD-213
type: task
title: Load and run the management evaluation set per onboarded tenant on Staging
status: in_review
parent: AIAD-92
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 3230
pr: "369"
---
## Goal
`aiad eval-cases import --tenant <key> <file>` loads the COO-confirmed cases into `app.eval_case` (tenant-scoped, RLS) on Staging only; the Staging deploy runs them per onboarded tenant; results keep no answer text.

Brief: [docs/tasks/AIAD-213.md](../../tasks/AIAD-213.md) · Requirements: REQ-080, REQ-041, REQ-078 · Sprint: 3 · Branch: `feat/AIAD-213-management-eval-set-staging`

## Areas likely touched
- `backend/src/aiad/eval/import_cases.py`, `backend/src/aiad/cli.py`
- `backend/tests/eval/test_import_cases.py`

## Acceptance checks
- Given `AIAD_ENV=dev`, when import runs, then it exits 1 (REQ-078).
- Given synthetic fixtures for two tenants, when the import and the Staging eval step run in the tests, then each tenant has a management-set result, score >= 90% to pass (REQ-080). The run on the real Staging stack is AIAD-448.

## Dependencies
- AIAD-172
- AIAD-174

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Scope note added for the MOCO scope (Management 2026-11-30): see docs/tasks/AIAD-213.md.
- 2026-12-09 (planner): Tech Lead decision 2026-12-09 (relayed by the Orchestrator): build and merge the code now with tests on synthetic fixtures. The Staging run with the management question set moves to the external item AIAD-448, which depends on AIAD-213 and AIAD-150. AIAD-150 is no longer a dependency of this task.
- 2026-12-09 (planner): backlog -> ready
- 2026-12-09 (planner): backlog -> ready by hand: brief updated, dependencies AIAD-172 and AIAD-174 done; promote does not move it before this planning PR merges.
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09: PR #369
