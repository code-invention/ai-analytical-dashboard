---
key: AIAD-482
type: bug
title: Sidebar links below the fold cannot be seen or reached at 200% zoom
status: backlog
parent: AIAD-88
labels:
  - frontend
  - risk:low
---
Environment: neither Dev nor Staging; local build of commit 8d9749f8 (`vite preview`, mocked API, synthetic data); found by the manual check AIAD-220 (AI agent, scripted key presses, no screen reader). Browsers: Chrome 158, Edge 159, Firefox 159.

## Steps to reproduce
1. Sign in as an Admin and Management user (15 sidebar links) and open any page, for example `/`.
2. Set the viewport to 640 x 400 CSS px with device scale factor 2 (a 1280 x 800 window at 200% zoom, ADR-015).
3. Press Tab until the focus is on "Upload data", then on "AI caps". Or scroll the page with the mouse wheel and look for the links.
Reproduced twice per browser in Chrome, Edge and Firefox. A Management-only user (9 links) loses "Upload data" and "Risk thresholds".

## Expected / Actual
Expected: every sidebar link is visible or reachable by scrolling at 200% zoom, and a focused link is visible (WCAG 1.4.4, 2.4.7; on the Data sources page also 2.4.11, REQ-076).
Actual: the sidebar is `sticky top-0 h-screen` without `overflow-y-auto`. At a height of 400 px it shows the links down to "Clients". The links below it sit at y 420 to 700, outside the viewport, and a page scroll does not move them. A keyboard user tabs onto links that cannot be seen. A mouse user cannot reach them. Code: `frontend/src/components/shell/AppSidebar.tsx`.

Severity: major (functions are unreachable by mouse and invisible by keyboard at 200% zoom; REQ-076 fails)

Linked story: AIAD-88, requirement: REQ-076

## Log
- 2026-12-15 (qa-engineer): created
