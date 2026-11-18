---
key: AIAD-146
type: task
title: Define the versioned widget spec, its JSON Schema and the validate endpoint
status: done
parent: AIAD-36
labels:
  - backend
  - risk:low
  - sprint-1
estimate: S
rank: 1430
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/50
---
## Goal
One Pydantic model `WidgetSpec` (`spec_version`, `type` kpi|line|bar|table, `title`, `query` {metric|dataset, dimensions, filters, time_range, compare_to, target}, `options`, `layout`) generates `docs/api/widget-spec.schema.json` and TypeScript types; `POST /api/widgets/validate` returns 422 problem details for an invalid spec.

Brief: [docs/tasks/AIAD-146.md](../../tasks/AIAD-146.md) · Requirements: REQ-024, REQ-034 · Sprint: 1 · Branch: `feat/AIAD-146-widget-spec-schema`

## Areas likely touched
- `backend/src/aiad/dashboards/spec.py`, `backend/src/aiad/api/widgets.py`
- `docs/api/widget-spec.schema.json`
- `frontend/src/generated/widget-spec.ts` (generated; script in `frontend/package.json`)
- `backend/tests/dashboards/test_spec.py`

## Acceptance checks
- Given an invalid spec, when it is validated or saved, then AIAD returns 422 and saves nothing (REQ-024).

## Dependencies
- AIAD-104

## Log
- 2026-11-10 (planner): created
- 2026-11-17 (claude-code): backlog -> ready (dependencies done)
- 2026-11-17 (backend-engineer): ready -> in_progress
- 2026-11-17 (backend-engineer): in_progress -> in_review
- 2026-11-18 (orchestrator): in_review -> done
