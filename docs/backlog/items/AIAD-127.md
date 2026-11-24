---
key: AIAD-127
type: task
title: Define the connector contract, the allowlisted raw writer and the sync tables
status: done
parent: AIAD-13
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1240
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/80
---
## Goal
A Python protocol `Connector` (`describe()`, `test_connection()`, `backfill(cursor)`, `incremental(cursor)`, `reconcile()`, `live_lookup(kind, ref)`), one `write_raw()` that drops every field outside the `describe()` allowlist, and tables `app.connector`, `app.sync_cursor`, `app.sync_run` (tenant, source, job type, start, end, counts, status, error) with RLS.

Brief: [docs/tasks/AIAD-127.md](../../tasks/AIAD-127.md) · Requirements: REQ-001, REQ-077, REQ-016 · Sprint: 1 · Branch: `feat/AIAD-127-connector-contract-raw-writer`

## Areas likely touched
- `backend/src/aiad/sync/contract.py`, `sync/raw_writer.py`, `sync/runs.py`
- `backend/migrations/versions/0005_sync_tables.py`
- `backend/tests/sync/test_contract.py`, `test_raw_writer.py`

## Acceptance checks
- Given a payload with a field outside the allowlist, when `write_raw()` stores it, then the stored JSON lacks that field (REQ-077).
- Given any connector run, when it ends with success or failure, then `app.sync_run` has one row with all fields (REQ-001).
- Given an entity not in `describe()`, when a connector writes it, then `write_raw()` raises.

## Dependencies
- AIAD-118

## Log
- 2026-11-10 (planner): created
- 2026-11-23 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-24: ready -> in_progress
- 2026-11-24: in_progress -> in_review
- 2026-11-24 (orchestrator): in_review -> done
