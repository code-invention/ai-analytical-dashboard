---
key: AIAD-136
type: task
title: Sync the TeamOS projects database and client page properties, skipping
  excluded pages
status: done
parent: AIAD-17
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1330
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/114
---
## Goal
The TeamOS (Notion) connector stores the projects database (name, client, status, team and roles) and client page properties for pages shared with the integration, and `core.document` metadata for the index; excluded pages are skipped before any write.

Brief: [docs/tasks/AIAD-136.md](../../tasks/AIAD-136.md) · Requirements: REQ-005, REQ-057, REQ-077 · Sprint: 1 · Branch: `feat/AIAD-136-teamos-connector`

## Areas likely touched
- `backend/src/aiad/connectors/teamos/connector.py`, `teamos/mapping.py`
- `backend/tests/connectors/teamos/test_teamos.py`

## Acceptance checks
- Given an excluded page, when the sync runs, then nothing from it is stored (REQ-005, REQ-057).
- Given a page not shared with the integration, when the sync runs, then AIAD has no data from it.

## Dependencies
- AIAD-130
- AIAD-118
- AIAD-135

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): From AIAD-130 (PR #89): SourceClient raises RateLimitedError after MAX_RETRIES 429 answers; treat it as 'retry later' and never fail the run (REQ-011). Share one RequestBudget per (tenant, source) across backfill and incremental, built with budget_for(settings, ...).
- 2026-11-26 (orchestrator): Tech Lead 2026-11-26: AIAD-102 removed from the dependencies; code and tests use synthetic fixtures. The first real sync on Dev needs AIAD-102.
- 2026-11-26 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-30: ready -> in_progress
- 2026-11-30 (orchestrator): in_progress -> in_review
- 2026-11-30: Review follow-up: the incremental window is a fixed 2 days. When the worker is wired, incremental since must come from the last successful run, so edits made during a long outage are not lost.
- 2026-11-30 (orchestrator): Follow-up (review r3, minor, REQ-057 fail closed): plain_text keeps the text of a malformed part with type 'mention' whose 'mention' value is missing or not a mapping. Redact any part with type mention or a mention key unless it is a date mention, and add a unit test.
- 2026-11-30 (orchestrator): in_review -> done
- 2026-11-30 (planner): Follow-up planned: review notes (1) since from the last successful run is AIAD-269; (2) fail-closed excluded-pages loader is AIAD-270.
