---
key: AIAD-24
type: story
title: REQ-012 Prioritize incremental syncs over backfills fairly across tenants
status: backlog
parent: AIAD-1
labels:
  - backend
---
As a Management user, I want incremental syncs to run before backfills and workers to alternate between tenants, so that a large backfill of one tenant does not make the data of the other tenants stale.

## Acceptance criteria
- Given a queued backfill job and a queued incremental job, when a worker becomes free, then it takes the incremental job first.
- Given queued jobs of the same priority for two or more tenants, when workers take jobs, then they rotate between the tenants in turn.
- Given a running backfill for tenant A, when tenant B's hourly sync is due, then tenant B still meets the freshness target (REQ-075).

## Notes
- Requirement: REQ-012 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1, A.2.

## Definition of done
Tests tagged [REQ-012], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-11-10 (product-analyst): updated for the Tech Lead's decisions of 2026-11-10 (three tenants, rollout order)
