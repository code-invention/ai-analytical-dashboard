---
key: AIAD-316
type: task
title: "Sync TeamOS clients from the project rows: make the clients database optional"
status: done
parent: AIAD-17
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2104
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/210
---
## Goal
A TeamOS sync runs with only the projects database configured. The client of each project comes from the "Client" property of the project row, whatever its Notion type, and the sync creates one `core.client` per distinct client name and links the project to it. Today the sync refuses to start without `clientsDatabaseId`, and the real TeamOS has no clients database, so `core.client` stays empty and Client 360 has no clients.

Brief: [docs/tasks/AIAD-316.md](../../tasks/AIAD-316.md) · Requirements: REQ-005, REQ-030, REQ-057 · Sprint: 2 · Branch: `feat/AIAD-316-teamos-clients-from-projects`

## Areas likely touched
- `backend/src/aiad/sync/factories.py`, `backend/src/aiad/sync/connector_config.py`, `backend/src/aiad/admin/connectors.py`, `backend/src/aiad/connectors/teamos/connector.py`, `mapping.py`, `core_mapping.py` (only if needed), tests in `backend/tests/connectors/teamos/` and `backend/tests/sync/`, `docs/runbook.md`, `docs/api/openapi.yaml` (the new config key).

## Acceptance checks
- Given a notion config with only `projectsDatabaseId`, when a backfill runs, then it no longer raises and it stores the project rows (REQ-005).
- Given project rows whose "Client" is a select, a multi-select, rich text or a relation, when the sync maps them, then `core.client` has one row per distinct client and each project has the right `client_id` (REQ-005, REQ-030).
- Given two rows with "Acme GmbH" and " acme  gmbh", when they map, then they produce one client (normalized key) with the first-seen display name.
- Given a client name that no project row carries any more, when reconcile runs, then that client is deleted; a client still named by a row stays.
- Given a project row on an excluded page, when the sync runs, then neither the project nor its client name is stored (REQ-057).
- Given `clientProperty: "Kunde"` in the config, when the sync maps rows, then it reads that property.

## Dependencies
- None.

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (planner): backlog -> ready (dependencies done)
- 2026-12-04: ready -> in_progress
- 2026-12-04: in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
