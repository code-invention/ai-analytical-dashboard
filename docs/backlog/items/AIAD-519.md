---
key: AIAD-519
type: task
title: 'Notion: the name "Notion" in the pages, and more than one projects database'
status: done
parent: AIAD-356
labels:
  - backend
  - frontend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/442
---
## Goal
Each page names the source "Notion", not "TeamOS". In step 3 of the connection, the Admin selects each Notion database that holds projects, not one only.

Brief: [docs/tasks/AIAD-519.md](../../tasks/AIAD-519.md) · Requirements: REQ-091, REQ-005, REQ-030, REQ-088 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-519-notion-name-and-databases`

## Areas likely touched
- `backend/src/aiad/connectors/teamos/`, `backend/src/aiad/sync/` (`connector_config.py`, `factories.py`), `backend/src/aiad/admin/` (`connectors.py`, `access_messages.py`), tests.
- `frontend/src/features/` (`data-sources`, `client360`, `mapping`, `metrics`, `excluded-pages`), `frontend/e2e/`.
- `docs/` (user guide, architecture, connectors, requirements, OpenAPI).

## Acceptance checks
- Given the Data sources page, Client 360, the mapping pages and the Metrics page, then each shows "Notion" and no "TeamOS" (REQ-091).
- Given two selected databases, when a sync runs, then the rows of each are projects, and the same client name gives one client (REQ-005, REQ-030).
- Given a stored selection of one database, then it works with no change (REQ-091).
- Given a database that leaves the selection, then the warning names it, and the save follows the confirmation (REQ-091).
- Given a database that the Admin adds after the first import, then AIAD queues a full import (REQ-091, REQ-007).
- Given a new first database, then the keys of the clients do not change (REQ-030).
- End-to-end check: `cd frontend && npx playwright test aiad-374 aiad-418`

## Dependencies
- None.

## Log
- 2026-12-17 (orchestrator): created
- 2026-12-17 (orchestrator): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): Review 2 (PR 442) approved. Open low findings: (1) a projects database that is added while a full import runs gets no second full import; (2) a save that adds a database to a paused source is not refused, the user guide says to resume first; (3) the removal warning uses the singular when two or more databases without a title leave the selection.
- 2026-12-17 (orchestrator): in_review -> done
