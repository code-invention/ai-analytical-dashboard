---
key: AIAD-303
type: task
title: Decide how to audit refused agent tool calls
status: done
parent: AIAD-67
labels:
  - backend
  - risk:medium
  - sprint-2
rank: 2257
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/244
---
## Goal
PR #192 (AIAD-168) review finding 4: when the agent guard refuses a tool call (a tool outside the allowlist, or a `run_curated_sql` call that names a sensitive column), no audit trail records the refusal. A design choice is needed first: (a) an audit row in `app.audit_event` for each refused call, or (b) a structured log event with no prompt or answer text. Record the choice (an ADR if it changes the audit model), then implement it.

Decided 2026-12-04: option A1, marker-only summary (see Log).

Brief: [docs/tasks/AIAD-303.md](../../tasks/AIAD-303.md) · Requirements: REQ-055 · Sprint: 2 · Branch: `feat/AIAD-303-audit-refused-tool-calls`

Parent: AIAD-67 (REQ-055, record all AI activity in the audit log). Related: AIAD-168 (agent guards, PR #192), AIAD-160 (audit callback).

## Areas likely touched
- `backend/src/aiad/agent/graph.py` (`run_tools`, refusal path from AIAD-168)
- `backend/src/aiad/audit/callback.py`
- Tests: `backend/tests/agent/test_graph.py`, `backend/tests/agent/test_injection.py`, `backend/tests/audit/test_audit.py`

## Acceptance checks
- Given a model call to a tool outside the fixed set, when `run_tools` runs, then the tool does not run, the model gets `NOT_ALLOWED`, and exactly one `app.audit_event` row whose `input_summary` starts with `refused:` exists for that call, with `status = failed`, `step_type = tool_call`, `tool_name` = the requested name, `input_summary` exactly `refused:not_in_allowlist`, and the tenant, the user and the request ID (REQ-055).
- Given a `run_curated_sql` call that names a sensitive column, when `run_tools` runs, then the query does not run and exactly one row whose `input_summary` starts with `refused:` exists, with `status = failed`, `step_type = sql`, `tool_name = run_curated_sql` and `input_summary` exactly `refused:sensitive_sql`. No row holds the SQL text.
- Given a turn with one allowed and one refused call, when it ends, then the allowed call has its normal audit row and the refused call has exactly one row whose `input_summary` starts with `refused:`, with `tool_name` = the requested name.
- Given a requested tool name with characters outside `[A-Za-z0-9_.-]` or longer than 64 characters, when it is recorded, then the row stores `tool_name = unknown`.

## Dependencies

## Log
- 2026-12-03 (planner): created
- 2026-12-03 (planner): Created by the planner on Tech Lead request 2026-12-03 (PR #192 review finding 4). Do not start: needs a design decision and a brief first.
- 2026-12-04 (orchestrator): Tech Lead decision: option A1, marker-only summary (relayed by the main session). One app.audit_event row per refused call with the existing schema: status failed, step type tool_call (sql for run_curated_sql), tool_name validated against [A-Za-z0-9_.-]{1,64} or stored as unknown, summary holds only the marker refused:not_in_allowlist or refused:sensitive_sql, no refused SQL text. No migration, risk:medium. Start in the next /sprint batch.
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (backend-engineer): ready -> in_progress
- 2026-12-04 (backend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
