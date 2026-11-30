---
key: AIAD-167
type: task
title: Add live lookup tools for MOCO and HubSpot
status: backlog
parent: AIAD-51
labels:
  - backend
  - risk:high
  - sprint-2
estimate: S
rank: 2170
---
## Goal
`live_lookup_moco` (time entry descriptions only; MOCO contact details wait for the wider MOCO scope) and `live_lookup_hubspot` (contacts, notes, emails, activity) on the same framework; MOCO through the API (OQ-26 default until the MCP check says otherwise).

Brief: [docs/tasks/AIAD-167.md](../../tasks/AIAD-167.md) · Requirements: REQ-039 · Sprint: 2 · Branch: `feat/AIAD-167-live-lookup-moco-hubspot`

## Areas likely touched
- connector `live_lookup()` in `connectors/moco` and `connectors/hubspot`
- `backend/tests/agent/tools/test_live_lookup_moco_hubspot.py`

## Acceptance checks
- Given a MOCO or HubSpot lookup, when it ends, then nothing is stored in `raw`, `core` or `curated` (REQ-039).

## Dependencies
- AIAD-166
- AIAD-153
- AIAD-133

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-167.md.
