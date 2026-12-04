---
key: AIAD-331
type: task
title: Reject a blank TeamOS clientProperty and update the TeamOS docstrings
status: backlog
labels:
  - backend
  - risk:high
estimate: S
---
## Goal
Follow-up of the PR #210 review (AIAD-316, nits 2 to 4).
- `backend/src/aiad/admin/connectors.py`: a `clientProperty` of only whitespace (for example `" "`) is accepted. The sync then finds no client property, and the next reconcile deletes every name-derived client. Reject it with `pattern=r"\S"` and add the same rule in `docs/api/openapi.yaml`.
- `backend/src/aiad/connectors/teamos/mapping.py` and `connector.py`: update the module docstrings. Client names from the project rows now enter the result, and the clients database is optional.
- Optional: add a Postgres test that shows that reconcile deletes a `core.client` row that no project row names.

Requirements: REQ-005, REQ-030, REQ-057 · Sprint: not planned

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`, `docs/api/openapi.yaml`, `backend/src/aiad/connectors/teamos/mapping.py`, `backend/src/aiad/connectors/teamos/connector.py`, tests in `backend/tests/admin/` and `backend/tests/connectors/teamos/`

## Acceptance checks
- Given a notion config with `"clientProperty": " "`, when an Admin saves it, then the API answers 422 and the stored config is unchanged.
- Given a valid `clientProperty`, when an Admin saves it, then it is stored as before.

## Dependencies
- AIAD-316

## Log
- 2026-12-04 (orchestrator): created from the PR #210 review.
