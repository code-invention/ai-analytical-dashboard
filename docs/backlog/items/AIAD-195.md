---
key: AIAD-195
type: task
title: Add the drill-down panel and client links to Client 360
status: in_review
parent: AIAD-40
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: S
rank: 3050
pr: "378"
---
## Goal
Selecting a KPI, bar or table value opens a side panel with the records; client names in widgets and records link to `/clients/{id}`.

Brief: [docs/tasks/AIAD-195.md](../../tasks/AIAD-195.md) · Requirements: REQ-028 · Sprint: 3 · Branch: `feat/AIAD-195-drilldown-panel`

## Areas likely touched
- `frontend/src/features/dashboards/DrilldownPanel.tsx`, `DrilldownPanel.test.tsx`

## Acceptance checks
- Given a bar, when selected (mouse or keyboard), then the panel shows its records (REQ-028).
- Given a client name, when selected, then Client 360 opens.

## Dependencies
- AIAD-194
- AIAD-192

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (planner): brief names the design boards and the accessibility rule under Constraints (sprint-3 planning)
- 2026-12-09: backlog -> ready (dependencies done)
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (frontend-engineer): Design: the Artifact file list of design.url was readable, but the boards are not read here. Built from the existing dialog, card, empty and error state components (board 05 and 06 patterns) with no new style. The gap analysis names no side panel frame. Orchestrator decision under the standing instruction of 2026-12-09.
- 2026-12-09 (frontend-engineer): in_progress -> in_review
