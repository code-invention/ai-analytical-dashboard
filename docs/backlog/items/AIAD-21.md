---
key: AIAD-21
type: story
title: REQ-009 Reconcile deleted and out-of-scope records nightly
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
  - risk:high
---
As a Management user, I want AIAD to remove records that the source deleted or that left the sync scope, so that numbers match the sources and AIAD keeps no data that it may not keep.

## Acceptance criteria
- Given a record that the source deleted, when the nightly reconciliation runs, then AIAD removes it from `raw`, `core`, the curated views and the knowledge index.
- Given a Jira project that an Admin deselected or a TeamOS page that an Admin excluded, when the nightly reconciliation runs, then AIAD removes all its stored and indexed data.

## Notes
- Requirement: REQ-009 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1, 4.4.

## Definition of done
Tests tagged [REQ-009], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
