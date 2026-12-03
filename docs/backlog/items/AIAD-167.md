---
key: AIAD-167
type: task
title: Add live lookup tools for MOCO and HubSpot
status: done
parent: AIAD-51
labels:
  - backend
  - risk:high
  - sprint-2
estimate: S
rank: 2170
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/193
---
## Goal
`live_lookup_moco` (time entry descriptions and contact details, fetched at question time, never stored) and `live_lookup_hubspot` (contacts, notes, emails, activity) on the same framework. MOCO path: prefer the MOCO MCP server if OQ-26 (`docs/open-questions.md`, MOCO MCP vs API) shows that its one-time login holds unattended; otherwise use the read-only MOCO API (OQ-26 proposed default).

Brief: [docs/tasks/AIAD-167.md](../../tasks/AIAD-167.md) · Requirements: REQ-039 · Sprint: 2 · Branch: `feat/AIAD-167-live-lookup-moco-hubspot`

## Areas likely touched
- connector `live_lookup()` in `connectors/moco` and `connectors/hubspot`
- `backend/tests/agent/tools/test_live_lookup_moco_hubspot.py`

## Acceptance checks
- Given a MOCO or HubSpot lookup, when it ends, then nothing is stored in `raw`, `core` or `curated` (REQ-039).
- Given a question that needs a MOCO contact's details, when the agent answers, then `live_lookup_moco` fetches them live (MCP if OQ-26 supports it, otherwise the read-only API) and stores nothing (Tech Lead 2026-11-30).

## Dependencies
- AIAD-166
- AIAD-153
- AIAD-133

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-167.md.
- 2026-11-30 (planner): Tech Lead 2026-11-30: live MOCO contact lookups are allowed (not a sync, nothing stored). Prefer the MOCO MCP server if OQ-26 supports it, otherwise the read-only API. Brief updated.
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-03 (backend-engineer): ready -> in_progress
- 2026-12-03 (backend-engineer): in_progress -> in_review
- 2026-12-03 (backend-engineer): Out of scope (review of PR #193, finding 1): the live lookup tools (build_live_lookup_tools, build_moco_hubspot_tools) are not wired into the agent graph or worker; app.state.chat_turns has no composition root in src. Needs a planner task.
- 2026-12-03 (orchestrator): in_review -> done
