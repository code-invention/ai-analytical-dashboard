---
key: AIAD-303
type: task
title: Decide how to audit refused agent tool calls
status: backlog
parent: AIAD-67
labels:
  - backend
  - risk:medium
  - sprint-2
rank: 2257
---
## Goal
PR #192 (AIAD-168) review finding 4: when the agent guard refuses a tool call (a tool outside the allowlist, or a `run_curated_sql` call that names a sensitive column), no audit trail records the refusal. A design choice is needed first: (a) an audit row in `app.audit_event` for each refused call, or (b) a structured log event with no prompt or answer text. Record the choice (an ADR if it changes the audit model), then implement it.

No brief yet: the planner writes `docs/tasks/AIAD-303.md` after the decision. Until then, `promote` does not start this task.

Parent: AIAD-67 (REQ-055, record all AI activity in the audit log). Related: AIAD-168 (agent guards, PR #192), AIAD-160 (audit callback).

## Areas likely touched
- `backend/src/aiad/agent/graph.py` (`run_tools`, refusal path from AIAD-168)
- `backend/src/aiad/audit/callback.py` (options A1, A2, C); `backend/src/aiad/audit/writer.py` and a new migration in `backend/migrations/versions/` (option A2 only)
- `backend/src/aiad/logging.py` (options B, C)
- Tests: `backend/tests/agent/test_graph.py`, `backend/tests/agent/test_injection.py`, `backend/tests/audit/test_audit.py`, `backend/tests/test_logging.py`

## Acceptance checks
- To be written in the brief after the decision.

## Dependencies

## Log
- 2026-12-03 (planner): created
- 2026-12-03 (planner): Created by the planner on Tech Lead request 2026-12-03 (PR #192 review finding 4). Do not start: needs a design decision and a brief first.
- 2026-12-04 (orchestrator): Tech Lead decision: option A1, marker-only summary (relayed by the main session). One app.audit_event row per refused call with the existing schema: status failed, step type tool_call (sql for run_curated_sql), tool_name validated against [A-Za-z0-9_.-]{1,64} or stored as unknown, summary holds only the marker refused:not_in_allowlist or refused:sensitive_sql, no refused SQL text. No migration, risk:medium. Start in the next /sprint batch.
