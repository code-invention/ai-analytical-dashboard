---
key: AIAD-282
type: task
title: Register the HubSpot connector in the sync worker factories
status: done
parent: AIAD-18
labels:
  - backend
  - risk:high
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/160
---
## Goal
Register `hubspot` in `FACTORIES` in `backend/src/aiad/sync/factories.py` so the worker can run the HubSpot connector from AIAD-153. Without it, `open_connector(..., "hubspot")` raises `UnknownSourceError` and REQ-006 is not met end to end. From the PR #136 review.

Brief: [docs/tasks/AIAD-282.md](../../tasks/AIAD-282.md) · Requirements: REQ-006, REQ-007, REQ-070 · Sprint: 2 · Branch: `feat/AIAD-282-hubspot-factory`

## Areas likely touched
- `backend/src/aiad/sync/factories.py` (`hubspot_factory`: Bearer private app token, `SourceClient("hubspot", ..., post_allowlist=POST_ALLOWLIST)`, `HubSpotConnector`)
- `backend/tests/sync/test_factories.py`

## Acceptance checks
- The worker opens the HubSpot connector with the stored credential; a factory test proves the Bearer header and the POST allow-list.

## Dependencies
- AIAD-153

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01: re-keyed from AIAD-279
- 2026-12-01 (orchestrator): Re-keyed from AIAD-279 because the design-tokens item on docs/design-tokens-theme-brief uses AIAD-279 (Tech Lead approved).
- 2026-12-02 (planner): brief written (docs/tasks/AIAD-282.md)
- 2026-12-02 (backend-engineer): backlog -> ready (dependencies done)
- 2026-12-02 (backend-engineer): ready -> in_progress
- 2026-12-02 (backend-engineer): Out of scope, for the Orchestrator: no raw-to-core mapping and no HOOKS entry for hubspot yet; no backlog item covers it.
- 2026-12-02 (backend-engineer): in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
