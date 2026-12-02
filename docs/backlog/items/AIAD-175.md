---
key: AIAD-175
type: task
title: Add the propose_widget tool with interrupt and the proposal SSE event
status: done
parent: AIAD-54
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: M
rank: 2250
pr: "172"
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
- 2026-12-02: ready -> in_progress
- 2026-12-02: Scope note: the tool pauses with interrupt(); the pending proposal is in the checkpoint and in the graph result under __interrupt__. Mapping that interrupt to the SSE proposal event and resuming on approve/reject belongs to backend/src/aiad/agent/stream.py (AIAD-162, PR #169) and to AIAD-176 (approvals). Not duplicated here.
- 2026-12-02: in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
