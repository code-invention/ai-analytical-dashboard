---
key: AIAD-295
type: bug
title: Find the root cause of the Firefox content-process crash in the axe scan
  after a widget renders and remove the e2e exclude
status: backlog
labels:
  - frontend
  - risk:low
estimate: S
---
Environment: CI and local, Firefox (Playwright project `firefox`); found in PR #178 (AIAD-170).

## Steps to reproduce
1. In an earlier revision of `frontend/e2e/chat.spec.ts`, run the REQ-035 test on Firefox without the exclude.
2. The page renders a widget from a chat answer, then the axe scan runs.
3. Firefox fails with `frame.evaluate: Page crashed`.

## Expected / Actual
Expected: the axe scan finishes on Firefox like on Chromium. Actual: the content process crashes. It needs the live page after a widget rendered. A static copy of the DOM and CSS does not crash. Several axe rules crash on their own (for example `aria-allowed-attr`).

Note: on Firefox the e2e exclude covers the whole chat panel section (`main section`), not only the widget, because excluding the widget alone still crashed. The page header is still scanned.

## Work
- Get a crash dump and find the root cause.
- File the upstream Firefox or axe bug.
- Remove the Firefox-only `.exclude()` in `frontend/e2e/chat.spec.ts`.

Severity: minor

## Log
- 2026-12-02 (frontend-engineer): created
