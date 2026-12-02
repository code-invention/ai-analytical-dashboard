---
key: AIAD-271
type: task
title: Align the connector config keys with the OpenAPI filters field of PUT
  /connectors/{source}
status: done
parent: AIAD-20
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/149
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
- 2026-12-02 (backend-engineer): ready -> in_review
- 2026-12-02 (orchestrator): in_review -> done
- 2026-12-02 (orchestrator): Done after code-reviewer APPROVE on a727e45. The item went from ready to in_review without in_progress; history is kept as is.
