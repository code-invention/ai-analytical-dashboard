---
key: AIAD-485
type: bug
title: Focus is lost to the page body after removing a client chip with the keyboard
status: backlog
parent: AIAD-88
labels:
  - frontend
  - risk:low
---
Environment: neither Dev nor Staging; local build of commit 8d9749f8 (`vite preview`, mocked API, synthetic data); found by the manual check AIAD-220 (AI agent, scripted key presses, no screen reader). Browsers: Chrome 158, Edge 159, Firefox 159.

## Steps to reproduce
1. Open `/dashboards/d1`. Tab to the "Clients" field, type "Fab", press ArrowDown and Enter. A chip "Remove client Fabrikam Demo GmbH" shows.
2. Press Tab to the chip button and press Enter.
Reproduced twice in Chrome, Edge and Firefox.

## Expected / Actual
Expected: the focus moves to the Clients field (or the next chip) after the removal.
Actual: the chip button leaves the page and the focus falls to `body`. The next Tab starts near the removed chip ("Clear filters"). Code: `frontend/src/features/dashboards/ClientSelect.tsx`.

Severity: minor

Linked story: AIAD-88, requirement: REQ-076

## Log
- 2026-12-15 (qa-engineer): created
