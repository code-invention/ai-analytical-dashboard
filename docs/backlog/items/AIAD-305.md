---
key: AIAD-305
type: task
title: Show Client 360 source records as links to the source systems
status: backlog
parent: AIAD-42
labels:
  - frontend
  - backend
  - risk:medium
  - sprint-2
rank: 2258
---
## Goal
The Client 360 page (AIAD-183, PR #195) shows MOCO, HubSpot and Jira source records as plain text (`MOCO: <name> <sourceId>`), not as links, because `GET /api/clients/{id}/360` returns no source URL per link. Only TeamOS pages are links. REQ-030 asks for links to the source records, so REQ-030 stays partial until this item is done. The Tech Lead accepted plain text for now (2026-12-03, PR #195 `Tech Lead: approve`) and asked for this follow-up.

Scope: add a source URL to each entry of `links[]` in the 360 contract (`backend/src/aiad/dashboards/client360.py`, `docs/api/openapi.yaml`), built from the source system's base URL and the record ID, and render it in `frontend/src/features/client360/Client360View.tsx` through the existing `safeHref` (http/https only). A record without a URL stays plain text.

Risk: risk:medium. It changes a public API contract and renders URLs that come from connector config and source IDs as links (the `safeHref` allowlist mitigates script URLs). It adds no auth logic, no migration, no new personal data and no config.

No brief yet: the planner writes `docs/tasks/AIAD-305.md` before it starts. Until then, `promote` does not start this task.

Source: PR #195 review (head f48fad9), Tech Lead check and finding 1. Related: AIAD-183, AIAD-182.

## Areas likely touched
- `backend/src/aiad/dashboards/client360.py`, `backend/tests/api/test_client360.py`, `docs/api/openapi.yaml`
- `frontend/src/features/client360/Client360View.tsx`, `frontend/src/features/client360/api.ts`, `frontend/src/features/client360/strings.ts`, `frontend/src/features/client360/client360.test.tsx`

## Acceptance checks
- To be written in the brief (REQ-030).

## Dependencies
- AIAD-183

## Log
- 2026-12-03 (planner): created
- 2026-12-03 (planner): Created by the planner on Tech Lead request 2026-12-03 (PR #195 review finding 1; plain text accepted for now). Do not start: needs a brief first.
