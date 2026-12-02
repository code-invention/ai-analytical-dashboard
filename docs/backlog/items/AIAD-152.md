---
key: AIAD-152
type: task
title: Create curated pipeline and delivery health with agg_issue_daily
status: done
parent: AIAD-31
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2020
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/148
---
## Goal
`curated.agg_issue_daily` and the views `v_pipeline` (HubSpot deals per stage, client, owner) and `v_delivery_health` (overdue share, sprint completion, open bugs count and age per project).

Brief: [docs/tasks/AIAD-152.md](../../tasks/AIAD-152.md) · Requirements: REQ-019, REQ-029, REQ-031 · Sprint: 2 · Branch: `feat/AIAD-152-curated-pipeline-delivery`

## Areas likely touched
- `backend/migrations/versions/0015_curated_pipeline_delivery.py`
- `backend/tests/metrics/test_curated_delivery.py`

## Acceptance checks
- Given synthetic issues and sprints, when `v_delivery_health` is queried, then overdue share, sprint completion and open bugs match expected values (REQ-019).
- Given no HubSpot data, when `v_pipeline` is queried, then it returns 0 rows without error.

## Dependencies
- AIAD-274
- AIAD-140
- AIAD-134

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (orchestrator): added dependency AIAD-274 (follow-up from the AIAD-270 reviews)
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_review
- 2026-12-02 (backend-engineer): v_delivery_health has no per-period view (REQ-019 'per period'); the 0016 seeded draft definitions for delivery_health and pipeline do not match the views and need new text before Management approval (REQ-020)
- 2026-12-02 (orchestrator): in_review -> done
