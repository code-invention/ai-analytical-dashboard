---
key: AIAD-486
type: bug
title: Focus is lost to the page body after the Day or Month toggle on the AI
  usage screen
status: backlog
parent: AIAD-88
labels:
  - frontend
  - risk:low
---
Environment: neither Dev nor Staging; local build of commit 8d9749f8 (`vite preview`, mocked API, synthetic data); found by the manual check AIAD-220 (AI agent, scripted key presses, no screen reader). Browsers: Chrome 158, Edge 159, Firefox 159.

## Steps to reproduce
1. Open `/admin/ai-usage`. Tab to the "Month" button in the "Group by" group.
2. Press Enter.
Reproduced twice in Chrome, Edge and Firefox.

## Expected / Actual
Expected: the "Month" button keeps the focus and `aria-pressed` is true.
Actual: `aria-pressed` turns true, but the focus falls to `body`. The code shows a loading state while the query is pending (`usage.isPending`); the likely cause is that the toggle is unmounted then. Code: `frontend/src/features/admin/ai/AiUsage.tsx`.

Severity: minor

Linked story: AIAD-88, requirement: REQ-059, REQ-076

## Log
- 2026-12-15 (qa-engineer): created
