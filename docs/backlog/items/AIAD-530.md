---
key: AIAD-530
type: task
title: Read the HubSpot pipelines and store the stage name of each deal
status: done
parent: AIAD-18
labels:
  - backend
  - data
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/453
---
## Goal
A deal in a dashboard shows the name of its stage, not the HubSpot stage ID. The sync reads the deal pipelines of the HubSpot account and stores one record per stage in `raw.record`. At the end of a run, the mapper writes the stage name and the stage position to each deal in `core.deal`. If HubSpot refuses the pipelines read, the sync continues and the deals keep the stage ID. From the Tech Lead request of 2026-12-23: each connected app shows its data after a sync.

## Areas likely touched
- `backend/src/aiad/connectors/hubspot/connector.py`, `mapping.py`, `core_mapping.py`
- A migration: `core.deal` gets the columns `stage_label` and `stage_position`
- `docs/architecture.md`, `docs/technical/connectors.md`, `docs/technical/data-model.md`

## Acceptance checks
- Given a HubSpot account with a pipeline and its stages, when a sync run ends, then each deal has the name and the position of its stage (REQ-006, REQ-016).
- Given two pipelines, then the stage name starts with the name of its pipeline.
- Given HubSpot refuses the pipelines read, then the run succeeds and the deals keep the stage ID.
- Only allowlisted fields are stored (REQ-077).

## Dependencies
- AIAD-289

## Log
- 2026-12-23 (main-session): created
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): in_review -> done
