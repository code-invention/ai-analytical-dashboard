---
key: AIAD-404
type: task
title: Add an API that links an unlinked source record to an existing AIAD
  client or project
status: done
parent: AIAD-29
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2905.7
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/299
---
## Goal
An Admin links one unlinked source record to an AIAD registry client or project that exists already, through `POST /api/admin/registry/{entityType}/{recordId}/links`. Today only a confirmed AI suggestion links a record to an existing client, and a rejected suggestion never comes back (open point of the AIAD-191 split, planner 2026-12-08: REQ-017 needs the direct link).

Brief: [docs/tasks/AIAD-404.md](../../tasks/AIAD-404.md) · Requirements: REQ-017 · Risk: risk:high (new migration with a SECURITY DEFINER function) · Estimate: M · Sprint: 2 (rank 2905.7, Tech Lead 2026-12-08) · Branch: `feat/AIAD-404-registry-link-record` · Approx. lines: 260 · Tokens: ≈1.3M

## Areas likely touched
- new Alembic revision (the next free revision on `development` at build time; one head only)
- `backend/src/aiad/admin/registry.py`
- `docs/api/openapi.yaml`
- `backend/tests/admin/test_registry.py`, `backend/tests/isolation/`

## Acceptance checks
- Given an AIAD client and an unlinked source record, when the Admin posts the link, then the API answers 201 and the record is a confirmed link of the client (REQ-017).
- Given a client with one linked record, when the Admin links a second record of the same source, then both links are stored (REQ-017).
- Given a linked record, then 409; given an unknown record or source record, then 404; given a non-Admin, then 403 (REQ-017).
- Given two tenants, then an Admin of one tenant cannot link a record of the other.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_registry.py tests/admin/test_links.py tests/isolation`

## Dependencies
- None.

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): backlog -> ready
- 2026-12-08 (planner): Tech Lead 2026-12-08: label sprint-2
- 2026-12-08 (orchestrator): ready -> in_review
- 2026-12-08 (orchestrator): in_review -> done
