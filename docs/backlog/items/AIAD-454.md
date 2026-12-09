---
key: AIAD-454
type: task
title: "Jira deselect: carry the deselected projects through the cleanup
  confirmation, a TeamOS guard test, and removal_confirmed only for a queued
  job"
status: backlog
parent: AIAD-21
labels:
  - backend
  - risk:high
estimate: M
---
## Goal
Follow-ups of PR #348 (AIAD-383, APPROVE on 8bb53cc5):
1. PR body, "Decisions": when the guard stops a run that has a confirmed deselect and a real loss, the Admin sees counts without the deselected rows. After "Confirm the cleanup", the next run can stop once more, because the confirmation job has no `deselectedProjects`. It is safe (the run stops), but the Admin must confirm twice. Carry the deselected project keys through the confirmation job. The keys still come from the server, and the reconcile still skips only `deselected - current` (the fix of review round 1).
2. Final review, finding 1: no test pins the rule "A TeamOS database change never skips the guard". Add a `[REQ-009]` integration test: PUT `/api/admin/connectors/notion` with `confirmRemoval: true`, then assert that the queued payload is `{"source": "notion"}` and that the audit summary is `source=notion`.
3. Final review, finding 3: when a reconcile job is queued or running already, `enqueue` returns false, but the audit still records `removal_confirmed=true` (`backend/src/aiad/admin/connectors.py`, line 623). Record `removal_confirmed` only when the job that carries the keys is queued.

Not in scope: the sprint rule of final review finding 2 (a sprint counts under its main project only). The code comment documents that limit.

Source: PR #348 body (Decisions) and review findings 1 and 3. Requirements: REQ-009, REQ-091, REQ-095 · Not planned in a sprint (no brief; the Tech Lead plans it). Risk: risk:high (the reconcile deletes stored records that can hold personal data).

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`, the confirm-cleanup path of the reconcile guard
- `backend/src/aiad/sync/reconcile.py`
- `backend/tests/admin/test_connector_config.py`, `backend/tests/sync/test_reconcile.py`

## Acceptance checks
- Given a confirmed Jira deselect and a guard stop for a real loss, when the Admin confirms the cleanup, then the next run does not stop again for the deselected projects (REQ-009, REQ-095).
- Given a TeamOS connector PUT with `confirmRemoval: true`, then the queued payload carries no deselected projects (REQ-009).
- Given a reconcile job that is queued already, when the Admin confirms a deselect, then the audit row does not say `removal_confirmed=true` (REQ-095).

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from PR #348 (body and review findings 1 and 3)
