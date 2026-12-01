---
key: AIAD-283
type: task
title: "Fix the red development build: pass open_connector to run_backfill in
  the TeamOS core-mapping test"
status: done
parent: AIAD-20
labels:
  - backend
  - risk:low
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/144
---
## Goal
`development` is red since 1946e66: mypy fails at `backend/tests/connectors/teamos/test_core_mapping.py:244`. The test from #138 (AIAD-274) calls `run_backfill` with a connector, but #140 (AIAD-272) changed `run_backfill` to take `open_connector`. Wrap the connector with the `opened()` test helper. Test-only change.

## Areas likely touched
- `backend/tests/connectors/teamos/test_core_mapping.py`

## Acceptance checks
- mypy and the backend tests pass in CI on `development`.

## Dependencies
- AIAD-272
- AIAD-274

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01: re-keyed from AIAD-282
- 2026-12-01 (orchestrator): Re-keyed from AIAD-282, which the HubSpot factory item on #136 uses.
- 2026-12-01 (orchestrator): backlog -> ready
- 2026-12-01 (orchestrator): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
