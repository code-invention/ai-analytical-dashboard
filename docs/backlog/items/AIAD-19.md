---
key: AIAD-19
type: story
title: REQ-007 Backfill 24 months of history with resume
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
---
As a Management user, I want AIAD to load 24 months of history for every connected source, so that trends and comparisons work from the first day.

## Acceptance criteria
- Given a newly connected source, when the backfill starts, then AIAD loads the in-scope records of the last 24 months.
- Given a running backfill, when the worker stops (restart, crash or rate limit), then the backfill resumes from its last checkpoint and creates no duplicate records.
- Given a finished backfill, when an Admin opens the sync overview, then the run shows as complete with record counts per entity.

## Notes
- Requirement: REQ-007 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1.
- History beyond 24 months is "not decided yet" (PRD section 3). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-007], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
