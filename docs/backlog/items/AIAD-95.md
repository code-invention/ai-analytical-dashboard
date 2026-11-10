---
key: AIAD-95
type: story
title: REQ-083 Support desktop browsers with an English interface
status: backlog
parent: AIAD-12
labels:
  - frontend
---
As a Management user, I want AIAD to work in my desktop browser in English, so that I can use it on my work computer.

**Requirement:** AIAD supports desktop browsers only. The interface is English. The AI replies in the user's language. Mobile layouts are out of scope.

**Target:** All end-to-end tests pass on the supported desktop browsers (proposed: current Edge, Chrome and Firefox, OQ-24).

## Acceptance criteria
- Given the supported desktop browsers, when the end-to-end suite runs, then all tests pass in each browser.

## Notes
- Requirement: REQ-083 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5.

## Definition of done
Tests tagged [REQ-083], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
