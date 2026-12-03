---
key: AIAD-182
type: task
title: Add GET /api/clients and GET /api/clients/{id}/360
status: done
parent: AIAD-42
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2320
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/191
---
## Goal
The Client 360 API returns hours per person (from MOCO time entries on linked projects), open deals, Jira delivery health, a TeamOS client page summary and source links, using confirmed links only; a source without a link returns `{"status":"no_linked_record"}`.

Brief: [docs/tasks/AIAD-182.md](../../tasks/AIAD-182.md) · Requirements: REQ-030, REQ-017, REQ-053 · Sprint: 2 · Branch: `feat/AIAD-182-client-360-api`

## Areas likely touched
- `backend/src/aiad/api/clients.py`, `backend/src/aiad/dashboards/client360.py`, `curated.v_client_360_*` views migration
- `backend/tests/api/test_client360.py`

## Acceptance checks
- Given a client with no HubSpot link, when loaded, then the deals section says "no linked record" (REQ-030).
- Given an unconfirmed suggestion, when loaded, then its records are not included (REQ-017).

## Dependencies
- AIAD-274
- AIAD-152
- AIAD-157
- AIAD-158

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-182.md.
- 2026-12-01 (orchestrator): added dependency AIAD-274 (follow-up from the AIAD-270 reviews)
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-03: ready -> in_progress
- 2026-12-03: in_progress -> in_review
- 2026-12-03 (backend-engineer): Limit: the open-deal filter knows only HubSpot default-pipeline stages (closedwon, closedlost). Closed deals in custom pipelines use numeric stage IDs and count as open, because the sync stores dealstage and no status. Proposed follow-up: sync the pipeline stage metadata (isClosed) and filter on it. No new item created.
- 2026-12-03 (orchestrator): in_review -> done
