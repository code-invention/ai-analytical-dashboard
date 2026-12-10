---
key: AIAD-198
type: task
title: Replace datasets on re-upload and use them in widgets and the
  query_dataset tool
status: in_review
parent: AIAD-60
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3080
pr: "398"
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
- 2026-12-09 (backend-engineer): backlog -> in_progress
- 2026-12-09 (backend-engineer): Orchestrator decisions (standing instruction, 2026-12-09). (1) Re-upload rule: the confirm body takes an optional replaceDatasetId. With it, the confirm replaces the rows and the mapping of that dataset in one transaction; without it, the confirm creates a new dataset as in AIAD-197. The user chooses the dataset, so no file name guess can replace the wrong data. (2) core.dataset gets uploaded_at (the upload date shown as freshness). (3) Migration 0053 adds core.replace_dataset, curated.v_dataset_rows and curated.v_dataset.
- 2026-12-10 (orchestrator): in_progress -> in_review
- 2026-12-10 (backend-engineer): Orchestrator decision (standing instruction of the Tech Lead): about 757 added lines (322 of them tests) are accepted above the 400-line guideline. The dataset replace, the query tool and their tests are one logical change. A split would cost another review round on the stacked migration chain (0053-0058).
