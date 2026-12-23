---
key: AIAD-531
type: task
title: Show open deals, open deal value and deals per stage and owner as
  dashboard widgets
status: done
parent: AIAD-18
labels:
  - backend
  - frontend
  - data
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/454
---
## Goal
Management sees the HubSpot pipeline in dashboard widgets: the number of open deals, the open deal value, the open deals and their value for each stage, and the deals for each owner. Today the only HubSpot figure is the number of all deals.

## Areas likely touched
- A migration: the view `curated.v_deal` (one row per deal, with stage, owner and client names)
- `backend/src/aiad/metrics/compiler.py`, `metrics/definitions.py`, `metrics/drilldown.py`
- `frontend/src/features/dashboards/catalog.ts`, the strings and the widget tests
- `docs/api/`, `docs/technical/`

## Acceptance checks
- Given open, won and lost deals, then the widget "Open deals" counts the open deals only, and "Open deal value" sums their amounts (REQ-019, REQ-024).
- Given deals in more than one stage, then the bar widget shows one bar for each stage, in the order of the pipeline.
- Given a deal owner, then the table "Deals per owner" shows the name of the person.
- Given a user without the Management role, then the view gives no row (REQ-019).
- The Metrics page describes each new figure (REQ-020).

## Dependencies
- AIAD-289
- AIAD-530

## Log
- 2026-12-23 (main-session): created
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): in_review -> done
