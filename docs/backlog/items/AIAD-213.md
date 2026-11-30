---
key: AIAD-213
type: task
title: Load and run the management evaluation set per onboarded tenant on Staging
status: backlog
parent: AIAD-92
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 3230
---
## Goal
`aiad eval-cases import --tenant <key> <file>` loads the COO-confirmed cases into `app.eval_case` (tenant-scoped, RLS) on Staging only; the Staging deploy runs them per onboarded tenant; results keep no answer text.

Brief: [docs/tasks/AIAD-213.md](../../tasks/AIAD-213.md) · Requirements: REQ-080, REQ-041, REQ-078 · Sprint: 3 · Branch: `feat/AIAD-213-management-eval-set-staging`

## Areas likely touched
- `backend/src/aiad/eval/import_cases.py`, `backend/src/aiad/cli.py`
- `backend/tests/eval/test_import_cases.py`

## Acceptance checks
- Given `AIAD_ENV=dev`, when import runs, then it exits 1 (REQ-078).
- Given a Staging deploy, when it ends, then each onboarded tenant has a management-set result, score >= 90% to pass (REQ-080).

## Dependencies
- AIAD-172
- AIAD-174
- AIAD-150

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Scope note added for the MOCO scope (Management 2026-11-30): see docs/tasks/AIAD-213.md.
