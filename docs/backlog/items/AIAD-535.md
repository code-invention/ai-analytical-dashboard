---
key: AIAD-535
type: task
title: Create one dashboard per connected app after its first import, and test
  that each synced entity has a screen
status: done
parent: AIAD-41
labels:
  - backend
  - frontend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/458
---
## Goal
Each connected app has its own dashboard, created after the first successful import of that app: MOCO, Jira, TeamOS, HubSpot and Asana. A tenant that imported before this task gets the dashboards after its next sync. A test fails when a connector stores an entity that no screen shows, so a new entity cannot go unseen.

## Areas likely touched
- `backend/src/aiad/dashboards/prebuilt/` (one spec file for each app), `dashboards/seed_job.py`, `admin/prebuilt_dashboards.py`
- A migration, if the function `app.ensure_prebuilt_dashboard` or the count function changes
- `frontend/src/features/dashboards/` (the list groups the app dashboards)
- A coverage test that reads the connector allowlists
- `docs/user-guide.md`, `docs/technical/`

## Acceptance checks
- Given the first successful import of an app, then the dashboard of that app exists and every Management user can view it (REQ-094).
- Given an Admin deleted an app dashboard, then the next sync does not create it again.
- Given a tenant with imports from before this task, then its next sync creates the missing app dashboards.
- Given a connector entity without a screen and without an entry in the list of known exceptions, then the coverage test fails.

## Dependencies
- AIAD-531
- AIAD-533
- AIAD-534

## Log
- 2026-12-23 (main-session): created
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): Review of d7b9ef64: APPROVE. Findings 1 to 4 (non-blocking, nits) go into AIAD-536 as a follow-up section: the text on the removed title, a test for a failed incremental run, the shared enqueue transaction, the fallback mark of the app card.
- 2026-12-23 (main-session): in_review -> done
