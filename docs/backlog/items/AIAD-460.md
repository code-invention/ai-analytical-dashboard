---
key: AIAD-460
type: task
title: "Eval case import: refuse non-finite expected numbers; say in the runbook
  that --tenant does not check the tenant status"
status: backlog
parent: AIAD-92
labels:
  - backend
  - risk:low
estimate: S
---
## Goal
Two non-blocking findings of the PR #369 review (AIAD-213, APPROVE on 683f596e):
1. Finding 1: `expected_number` in `backend/src/aiad/eval/import_cases.py` (line 64) accepts `.nan`, `.inf` and `-.inf`, and the `numeric` column stores them. Such a case imports, but it can never be graded correct, so it lowers the score of the tenant without a message. Refuse non-finite values (`math.isfinite`) with the same message as other invalid numbers, and add a test case.
2. Finding 2: since the owner engine left the eval command, `--tenant` no longer checks that the tenant is `live` (`backend/src/aiad/cli.py` lines 261-264). The deploy passes only live keys, so only manual runs are affected. Say in the `--tenant` row of the runbook that the command does not check the tenant status.

Source: PR #369 review, findings 1 and 2. Requirements: REQ-080, REQ-041 · Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- `backend/src/aiad/eval/import_cases.py` and its test
- `docs/runbook.md` (eval case import section)

## Acceptance checks
- Given a case file with `expected_number: .nan` or `.inf`, when the import runs, then it refuses the file and names the case position and ID only (REQ-080).

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #369 review (findings 1 and 2)
