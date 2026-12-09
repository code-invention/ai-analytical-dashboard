---
key: AIAD-198
type: task
title: Replace datasets on re-upload and use them in widgets and the
  query_dataset tool
status: backlog
parent: AIAD-60
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3080
---
## Goal
A confirmed mapping for an existing dataset replaces all its rows in one transaction; `curated.v_dataset_rows` exposes mapped rows; `GET /api/datasets` lists them; the query compiler accepts `query.dataset`; the agent tool `query_dataset` reads them and reports dataset name and upload date as freshness.

Brief: [docs/tasks/AIAD-198.md](../../tasks/AIAD-198.md) · Requirements: REQ-048, REQ-049 · Sprint: 3 · Branch: `feat/AIAD-198-dataset-replace-query-tool`

## Areas likely touched
- `backend/src/aiad/uploads/datasets.py`, `backend/src/aiad/agent/tools/query_dataset.py`, compiler change
- `backend/migrations/versions/<NNNN>_v_dataset_rows.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
- `backend/tests/uploads/test_datasets.py`

## Acceptance checks
- Given a re-upload with a confirmed mapping, when queried, then only new rows return (REQ-048).
- Given a mapped dataset, when the AI answers from it, then the sources show dataset name and upload date (REQ-049).

## Dependencies
- AIAD-197
- AIAD-147
- AIAD-161

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
