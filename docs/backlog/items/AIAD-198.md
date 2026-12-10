---
key: AIAD-198
type: task
title: Replace datasets on re-upload and use them in widgets and the
  query_dataset tool
status: done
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
- 2026-12-10 (orchestrator): Bot review APPROVE on 13cbfc17 (PR #398, review 3). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) no inner LIMIT 1000 in the dataset query (the paging contract applies); (2) sql_guard blocks curated.v_dataset_rows and curated.v_dataset, so uploaded rows reach the AI only through query_dataset; (3) replace_dataset checks that the upload is claimed; (4) about 757 added lines accepted as one logical change; (5) datasets of 0051 get uploaded_at = created_at. Non-blocking finding not fixed (follow-up for the planner): query_dataset lists the datasets as aiad_app before SET LOCAL ROLE aiad_ai (no data exposed, RLS is the same, but not least privilege). Follow-up for the planner: aiad_ai reads curated.v_knowledge_chunk via run_curated_sql and the results are not in UNAUDITED_RESULTS (audit gap, pre-existing). Tech Lead check line: SECURITY DEFINER core.replace_dataset (0053) relies on its tenant_id filter and the management role check; covered by the foreign-tenant 404 test.
- 2026-12-10 (orchestrator): in_review -> done
