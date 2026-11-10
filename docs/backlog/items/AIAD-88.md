---
key: AIAD-88
type: story
title: REQ-076 Meet WCAG 2.1 AA accessibility
status: backlog
parent: AIAD-12
labels:
  - frontend
---
As a Management user, I want AIAD to be usable with a keyboard, screen reader and large text, so that every colleague can use it.

**Requirement:** WCAG 2.1 AA: text contrast at least 4.5:1; information never by color alone (chart series also use labels or patterns); every function usable by keyboard with a visible focus; accessible names for inputs, buttons and charts; usable layout at 200% text size.

**Target:** 0 serious or critical axe-core violations on every page; manual keyboard and 200% zoom check passes on every page before Gate 4.

## Acceptance criteria
- Given each page, when the automated accessibility check runs, then it reports no serious or critical violation.
- Given only a keyboard, when a tester uses every function (including chat, approvals and grid layout), then all functions work with a visible focus.

## Notes
- Requirement: REQ-076 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5.

## Definition of done
Tests tagged [REQ-076], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
