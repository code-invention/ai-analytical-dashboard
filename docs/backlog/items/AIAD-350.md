---
key: AIAD-350
type: task
title: "Fix the client filter combobox keys: Escape resets the highlight, Enter
  applies the filters, hidden checkmark"
status: backlog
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
- 2026-12-07 (orchestrator): created
- 2026-12-07 (orchestrator): Follow-up of AIAD-300, from the non-blocking findings of the PR #259 review (head 112cb8d). (1) Escape keeps the old highlight, so the next ArrowDown skips or wraps: call setActive(-1) in the Escape branch (ClientSelect.tsx:55). (2) Enter in the field no longer applies the filters, because preventDefault() runs also when no option is highlighted: call it only when options[active] exists (ClientSelect.tsx:50). (3) The checkmark is part of the option's accessible name: wrap it in a span with aria-hidden=true (ClientSelect.tsx:113). A brief is needed before the item can be promoted.
