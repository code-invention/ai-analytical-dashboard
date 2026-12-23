---
key: AIAD-536
type: task
title: "Join the apps per client and project: hours and Asana tasks on the
  client page, widgets per AIAD project"
status: backlog
parent: AIAD-42
labels:
  - backend
  - frontend
  - data
  - risk:medium
estimate: L
---
## Goal
The apps join at the client and at the project. The client page shows the logged hours of the client again, and the Asana tasks of its linked projects. A widget can group a figure by the AIAD project where a source project has a link, so one row holds the hours, the issues and the tasks of the same project.

## Areas likely touched
- `backend/src/aiad/dashboards/client360.py`, a migration for the joined views
- `frontend/src/features/client360/`
- `backend/src/aiad/metrics/compiler.py`
- `docs/technical/`, `docs/user-guide.md`

## Acceptance checks
- Given a client with linked MOCO projects, then the client page shows the hours of the client (REQ-030).
- Given a client with a linked Asana project, then the client page shows the open, completed and overdue tasks of that project.
- Given a MOCO project and an Asana project that link to the same AIAD project, then the joined widget shows one row for that project.
- Given a user without the Management role, then no row is visible.

## Dependencies
- AIAD-533
- AIAD-534

## Log
- 2026-12-23 (main-session): created
