---
key: AIAD-202
type: task
title: "Build the Admin connectors screen: credentials, test, Jira projects,
  filters and sync overview"
status: backlog
parent: AIAD-70
labels:
  - frontend
  - risk:medium
  - sprint-3
estimate: M
rank: 3120
---
## Goal
Admins enter credentials (write-only fields), test the connection, select Jira projects (TAL disabled), set filters, start a backfill, and see the sync overview with run history.

Brief: [docs/tasks/AIAD-202.md](../../tasks/AIAD-202.md) · Requirements: REQ-002, REQ-010, REQ-058, REQ-007 · Sprint: 3 · Branch: `feat/AIAD-202-admin-connectors-sync-screen`

## Areas likely touched
- `frontend/src/routes/admin/connectors.tsx`, `frontend/src/features/admin/connectors/*`
- tests next to the components

## Acceptance checks
- Given saved credentials, when the screen reloads, then the secret field is empty with "saved" text (REQ-002).
- Given the Jira list, when shown, then TAL cannot be selected (REQ-010).
- Given a failing connector, when shown, then the error text is visible (REQ-058).

## Dependencies
- AIAD-201
- AIAD-155
- AIAD-131

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Scope note added for the MOCO scope (Management 2026-11-30): see docs/tasks/AIAD-202.md.
