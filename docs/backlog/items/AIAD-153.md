---
key: AIAD-153
type: task
title: Sync HubSpot companies, deals, owners and deal-company links
status: done
parent: AIAD-18
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2030
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/136
---
## Goal
The HubSpot connector syncs companies, deals (pipeline, stage, amount, close date, owner), deal-to-company links and owners with backfill and incremental; built and tested on synthetic fixtures; the real sync starts when access exists (OQ-04).

Brief: [docs/tasks/AIAD-153.md](../../tasks/AIAD-153.md) · Requirements: REQ-006, REQ-077 · Sprint: 2 · Branch: `feat/AIAD-153-hubspot-connector`

## Areas likely touched
- `backend/src/aiad/connectors/hubspot/connector.py`, `hubspot/mapping.py`
- `backend/tests/connectors/hubspot/test_hubspot.py`

## Acceptance checks
- Given synthetic payloads with contacts, notes and emails, when the sync runs, then none of them is stored (REQ-006).

## Dependencies
- AIAD-130
- AIAD-118

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01 (backend-engineer): backlog -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
