---
key: AIAD-271
type: task
title: Align the connector config keys with the OpenAPI filters field of PUT
  /connectors/{source}
status: ready
parent: AIAD-20
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: S
---
## Goal
Owner: solution architect, then the planner writes the brief. AIAD-270 reads the connector config as top-level keys (Jira `projects`, `sprintField`; TeamOS `projectsDatabaseId`, `clientsDatabaseId`; MOCO `areas`), documented in `docs/architecture.md` §5.0. `docs/api/openapi.yaml` (`PUT /api/admin/connectors/{source}`) puts the selection under `filters`, and no API or CLI writes these keys yet. Tech Lead decision 2026-12-01: keep the top-level keys in AIAD-270 and align later.

## Areas likely touched
- `docs/api/openapi.yaml`, `docs/architecture.md` §5.0
- `backend/src/aiad/sync/factories.py`, the connector config writer

## Acceptance checks
- The OpenAPI schema and the factories use one shape for the connector config.
- An Admin can write the Jira project selection and the TeamOS database IDs through the API or a CLI.

## Dependencies
- AIAD-270

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
