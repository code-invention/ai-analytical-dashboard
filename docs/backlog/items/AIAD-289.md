---
key: AIAD-289
type: task
title: Map HubSpot records from raw into core after each sync page
status: done
parent: AIAD-18
labels:
  - backend
  - risk:high
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/452
---
## Goal
Map HubSpot records (`owner`, `company`, `deal`, `deal_company`) from `raw.record` into `core` after each sync page, through a `"hubspot"` entry in `HOOKS` (`backend/src/aiad/sync/hooks.py`), like the MOCO, TeamOS (AIAD-274) and Jira (AIAD-281) mappers. Today no `HOOKS` entry exists for HubSpot, so after AIAD-282 HubSpot data stops in `raw` and the pipeline views and Client 360 get no HubSpot rows. Only allowlisted fields reach `core` (REQ-077); no contact detail (REQ-006). Check the `core` tables for clients, deals and owners first; if a table or column is missing, the brief names the migration. From the AIAD-282 brief (out of scope there) and the PR #152 review. No brief yet.

## Areas likely touched
- `backend/src/aiad/connectors/hubspot/core_mapping.py` (new), `backend/src/aiad/sync/hooks.py`
- `backend/tests/connectors/hubspot/test_core_mapping.py` (new)

## Acceptance checks
- Given a synthetic HubSpot page with an owner, a company, a deal and its deal-company link, when the page is written to `raw`, then the mapped `core` rows exist in the same transaction, and a link to a record of a later page is set at run end (REQ-006, REQ-016).
- Given the same page twice, when it is mapped, then the row counts do not change.

## Dependencies
- AIAD-282
- AIAD-281

## Log
- 2026-12-02 (planner): created
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): in_review -> done
