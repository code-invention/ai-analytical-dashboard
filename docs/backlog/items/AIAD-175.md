---
key: AIAD-175
type: task
title: Add the propose_widget tool with interrupt and the proposal SSE event
status: ready
parent: AIAD-54
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: M
rank: 2250
---
## Goal
`propose_widget(spec, target_widget_id?)` validates the spec, stores a pending proposal in the checkpoint (spec hash, user, dashboard), pauses the graph with `interrupt()`, and emits a `proposal` event with ID, proposed spec and, for a change, the current spec; nothing is written to `app` tables.

Brief: [docs/tasks/AIAD-175.md](../../tasks/AIAD-175.md) · Requirements: REQ-042, REQ-040 · Sprint: 2 · Branch: `feat/AIAD-175-propose-widget-interrupt`

## Areas likely touched
- `backend/src/aiad/agent/tools/propose_widget.py`
- `backend/tests/agent/tools/test_propose_widget.py`

## Acceptance checks
- Given a proposal, when it is shown, then no row in any `app` table changed (REQ-042).
- Given an API restart, when the user reopens the session, then the proposal is still pending (REQ-040).

## Dependencies
- AIAD-161
- AIAD-146

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
