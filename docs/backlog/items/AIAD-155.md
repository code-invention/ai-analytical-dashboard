---
key: AIAD-155
type: task
title: Add the connector config API with Jira project selection and sync filters
status: done
parent: AIAD-22
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: S
rank: 2050
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/153
---
## Goal
`PUT /api/admin/connectors/{source}` saves enable flag and filters; `GET /api/admin/connectors/jira/projects` lists projects with TAL marked not selectable; saving changed filters queues a reconciliation for the removed scope.

Brief: [docs/tasks/AIAD-155.md](../../tasks/AIAD-155.md) · Requirements: REQ-010, REQ-001 · Sprint: 2 · Branch: `feat/AIAD-155-connector-config-jira-projects`

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`
- `backend/tests/admin/test_connector_config.py`

## Acceptance checks
- Given TAL in a save request, when it is saved, then AIAD returns 422 (REQ-010).
- Given changed filters, when saved, then the next sync applies them and a reconcile job exists.
- Given a MOCO config update, when it tries to set or remove `areas`, then the stored `config.areas` does not change (REQ-086, OQ-47a).

## Dependencies
- AIAD-271
- AIAD-131
- AIAD-134

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (orchestrator): From the AIAD-137 review: the enable route must call queue_backfill when enabled changes from false to true (AIAD-137 goal).
- 2026-11-30 (planner): Scope note added for the MOCO scope (Management 2026-11-30): see docs/tasks/AIAD-155.md.
- 2026-11-30 (planner): Done-when added: a config update cannot set or remove config.areas (REQ-086, OQ-47a).
- 2026-12-01 (orchestrator): added dependency AIAD-271 (follow-up from the AIAD-270 reviews)
- 2026-12-02 (backend-engineer): AIAD-271: validate the request body against the OpenAPI schema and the per-source allowed keys before parse_config, return 422 for TAL in projects, then merge, parse, write (see architecture.md §5.0)
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_progress
- 2026-12-02: in_progress -> in_review
- 2026-12-02 (backend-engineer): in_review -> done
