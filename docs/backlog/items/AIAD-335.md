---
key: AIAD-335
type: task
title: "Hide Jira and HubSpot widgets on dashboards unless the connector is
  enabled: each widget names its sources"
status: done
parent: AIAD-36
labels:
  - frontend
  - backend
  - risk:low
  - sprint-2
estimate: M
rank: 2125
---
## Goal
Every widget in the dashboard API names the data sources of its metric (`sources`, read-only, from `METRICS[...].sources`; not a new key in the stored spec). The dashboard detail page, and so the Management Overview, hides a widget that needs `jira` or `hubspot` unless `GET /api/freshness` lists that source, and also while that call loads or fails (Tech Lead hide rule, `docs/plan.md` §13 answers 3 and 6). Gap from PR #228. Risk: risk:low. Estimate: M.

Brief: [docs/tasks/AIAD-335.md](../../tasks/AIAD-335.md) · Requirements: REQ-024, REQ-026, REQ-029, REQ-033, REQ-076 · Sprint: 2

## Areas likely touched
- `backend/src/aiad/metrics/compiler.py` (`widget_sources`), `backend/src/aiad/dashboards/service.py` (`_widget_json`), `docs/api/openapi.yaml` (`Widget.sources`), `backend/tests/api/test_dashboards.py`
- `frontend/src/features/dashboards/api.ts`, `frontend/src/features/dashboards/connectorRule.ts` (new) and its test, `frontend/e2e/screens/aiad-335.spec.ts` (new)
- Shared with AIAD-338: `frontend/src/routes/dashboards/$id.tsx` and `frontend/src/routes/dashboards/dashboard-route.test.tsx`. Do not batch AIAD-335 and AIAD-338 together.

## Acceptance checks
- Given a dashboard with `hours`, `pipeline`, `delivery_health` and dataset widgets, then the API lists `moco`, `hubspot`, `jira` and no source for them (REQ-024).
- Given `/api/freshness` without `jira` and `hubspot` (or still loading, or failed), then the Jira and HubSpot widgets are not in the page and get no query; MOCO widgets show (REQ-033, REQ-029).
- Given hidden widgets, when the user saves the layout, then the hidden widgets keep their stored position (REQ-026).
- Board screenshots at 1280×800 and 1536×900 next to board 08 frame A, no waiver; axe 0 serious or critical (REQ-076).
- End-to-end check: see the brief.

## Dependencies
- None.

## Log
- 2026-12-04 (planner): created
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review (PR https://github.com/code-invention/ai-analytical-dashboard/pull/237)
- 2026-12-04 (orchestrator): in_review -> done
