---
key: AIAD-487
type: bug
title: Bar and line charts keep a fixed 560 px width and are cut off in a
  narrower widget
status: backlog
parent: AIAD-88
labels:
  - frontend
  - risk:low
---
Environment: neither Dev nor Staging; local build of commit 8d9749f8 (`vite preview`, mocked API, synthetic data); found by the manual check AIAD-220 (AI agent, scripted key presses and screenshots). Browsers: Chrome 158 and Firefox 159 (same numbers).

## Steps to reproduce
1. Open a dashboard with a bar chart widget of 6 columns (`layout.w = 6`) at a 1280 x 800 window, for example `/dashboards/d1` with the widget "Hours by team" and three rows.
2. Look at the right edge of the chart. Measure the chart element and its card.
Reproduced twice in Chrome and once in Firefox; the Management Overview shows the same chart. In Edge the clip is visible in the 200% screenshots (not measured).

## Expected / Actual
Expected: the chart fits the width of its widget and shows every bar and axis label.
Actual: the chart element has the fixed style `width: 560px; height: 320px`. The card is 468 px wide, so the third bar and its label are cut off ("Ga" instead of "Gamma"). The same happens at 200% zoom. Code: `frontend/src/widgets/EChart.tsx` (fixed `SIZE`).

Severity: minor (content is lost for a user who cannot use the table view; the "Show as table" button gives the data)

Linked story: AIAD-88, requirements: REQ-024, REQ-076

## Log
- 2026-12-15 (qa-engineer): created
