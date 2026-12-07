---
key: AIAD-339
type: task
title: Make EChart fill its widget card so narrow charts show every category
status: backlog
parent: AIAD-41
labels:
  - frontend
  - risk:low
estimate: S
---
## Goal

## Areas likely touched

## Acceptance checks

## Dependencies

## Log
- 2026-12-04 (orchestrator): created
- 2026-12-04 (orchestrator): Description: frontend/src/widgets/EChart.tsx renders a fixed SIZE of 560 x 320 px, so a narrow card (Billable ratio per team, w4, at 1280 px) clips the chart and shows 2 of 4 teams. Make the chart fill its card. Un-fail the test.fail() case in frontend/e2e/screens/aiad-325.spec.ts (all 4 teams visible). Found in AIAD-325.
