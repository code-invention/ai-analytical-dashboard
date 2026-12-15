---
key: AIAD-484
type: bug
title: Focus is lost to the page body after a keyboard save on forms with a
  loading button
status: backlog
parent: AIAD-88
labels:
  - frontend
  - risk:low
---
Environment: neither Dev nor Staging; local build of commit 8d9749f8 (`vite preview`, mocked API, synthetic data); found by the manual check AIAD-220 (AI agent, scripted key presses, no screen reader). Browsers: Chrome 158, Edge 159, Firefox 159.

## Steps to reproduce
1. Open `/settings/risk`. Press Tab until "Save thresholds" has the focus.
2. Press Enter (or Space).
3. Read `document.activeElement` after the save, and press Tab.
Reproduced twice in Chrome, Edge and Firefox. Other forms use the same `Button` with `loading` (Save caps, Save on `/admin/onboarding`, Create dashboard, the mapping dialogs). They were not checked one by one; the fix belongs in `Button`.

## Expected / Actual
Expected: the focus stays on the Save button, or moves to a defined place such as the success message (WCAG 2.4.3).
Actual: `Button` sets the native `disabled` attribute while `loading` is true. The browser drops the focus from a disabled button, and it is not restored. After the save the focus is on `body`; the next Tab goes to the toast close button. Code: `frontend/src/components/ui/button.tsx` (`disabled={disabled || loading}`). Using `aria-disabled` with a blocked click keeps the focus.

Severity: minor (the keyboard user keeps working, but loses the place after every save)

Linked story: AIAD-88, requirement: REQ-076

## Log
- 2026-12-15 (qa-engineer): created
