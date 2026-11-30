---
key: AIAD-139
type: task
title: Match people across Entra ID, MOCO and Jira by email with manual overrides
status: done
parent: AIAD-30
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1360
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/116
---
## Goal
After each sync a worker job links `core.person_identity` records of Entra (from `app.user_account`), MOCO and Jira with the same company email (case ignored) to one `core.person`; `GET /api/admin/people/unmatched` lists people without a match; `PUT /api/admin/people/{id}/identities` sets a manual override that later syncs keep.

Brief: [docs/tasks/AIAD-139.md](../../tasks/AIAD-139.md) · Requirements: REQ-018 · Sprint: 1 · Branch: `feat/AIAD-139-people-matching`

## Areas likely touched
- `backend/src/aiad/model/people_matching.py`, `backend/src/aiad/admin/people.py`
- `backend/tests/admin/test_people.py`

## Acceptance checks
- Given `A.Person@x` in MOCO and `a.person@x` in Jira, when matching runs, then both link to one person (REQ-018).
- Given the Jira connector is disabled (Code Invention, Tech Lead 2026-11-26), when matching runs, then Entra and MOCO identities link and no Jira record is needed (REQ-018).
- Given a manual override, when the next sync runs, then the override stays.
- Given a person without a match, when the Admin opens the list, then the person is in "unmatched".

## Dependencies
- AIAD-132
- AIAD-134
- AIAD-124

## Log
- 2026-11-10 (planner): created
- 2026-11-26 (orchestrator): Tech Lead 2026-11-26: Jira is optional and off for Code Invention; matching must work with Entra and MOCO only.
- 2026-11-27 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-30: ready -> in_progress
- 2026-11-30 (orchestrator): in_progress -> in_review
- 2026-11-30 (backend-engineer): Sync-finish trigger deferred from AIAD-139: when a MOCO or Jira sync run finishes, enqueue the people.match job with a tenant-wide dedupe key (for example people.match:tenant). Until this is wired, matching does not run on its own; the outbox route people.match stays in place.
- 2026-11-30 (orchestrator): Orchestrator: the post-sync trigger for people.match is deferred to AIAD-138 (review r2 finding 3). AIAD-138 enqueues people.match with a per-tenant dedupe key when a MOCO or Jira sync run finishes, and replaces the per-event outbox dedupe for this route.
- 2026-11-30 (orchestrator): in_review -> done
