---
key: AIAD-375
type: task
title: "Add the Review clients API: look-alike groups and create clients from a
  source"
status: done
parent: AIAD-358
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 325
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/272
---
## Goal
An Admin sees the unlinked client records of a source with look-alike hints and creates one AIAD client per selected record in one action.

Brief: [docs/tasks/AIAD-375.md](../../tasks/AIAD-375.md) · Requirements: REQ-093, REQ-017, REQ-053 · Risk: risk:high · Estimate: M · Sprint: 2 (rank 325) · Branch: `feat/AIAD-375-review-clients-api` · Approx. lines: 350 · Tokens: ≈1.3M

## Areas likely touched
- `backend/src/aiad/admin/registry.py`
- `backend/src/aiad/admin/lookalike.py`
- `docs/api/openapi.yaml`

## Acceptance checks
- Given "Example Client GmbH" and "Example-Client GmbH", then the review returns one group with only the first selected (REQ-093).
- Given "Example Client AG" and an existing AIAD client "example client", then the record has the `existing_client` hint and is not selected (REQ-093).
- Given 11 selected records, one of which another Admin linked before the call, then the result is `{created: 10, unchanged: 1}` (REQ-093).
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_review_clients.py tests/admin/test_lookalike.py`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): backlog -> ready
- 2026-12-07: ready -> in_progress
- 2026-12-07: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
