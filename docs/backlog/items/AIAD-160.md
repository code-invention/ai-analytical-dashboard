---
key: AIAD-160
type: task
title: Create the append-only audit log and the agent audit callback
status: done
parent: AIAD-67
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2100
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/156
---
## Goal
`app.audit_event` (user, tenant, time, request ID, step type question|model_call|tool_call|sql|approval, tool name, input summary, tokens in/out, cost, duration, status) with INSERT and SELECT only for `aiad_app`; a LangGraph callback writes one row per question, model call, tool call and SQL query, including failed and stopped answers.

Brief: [docs/tasks/AIAD-160.md](../../tasks/AIAD-160.md) · Requirements: REQ-055, REQ-082 · Sprint: 2 · Branch: `feat/AIAD-160-audit-event-callback`

## Areas likely touched
- `backend/migrations/versions/0018_audit_event.py`
- `backend/src/aiad/audit/writer.py`, `audit/callback.py`
- `backend/tests/audit/test_audit.py`

## Acceptance checks
- Given an answered question with two tool calls and one SQL query, when it ends, then four or more rows exist with tokens, cost and duration (REQ-055).
- Given a stopped answer, when it ends, then a row with status `stopped` exists.
- Given `aiad_app` or `aiad_ai`, when it runs UPDATE or DELETE on `app.audit_event`, then Postgres rejects it.

## Dependencies
- AIAD-115
- AIAD-144

## Log
- 2026-11-10 (planner): created
- 2026-11-26 (orchestrator): From AIAD-142 (Tech Lead decision 2026-11-26): the audit log must also record metric definition approvals. See the note in docs/tasks/AIAD-160.md.
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (backend-engineer): ready -> in_progress
- 2026-12-02 (backend-engineer): in_progress -> in_review
- 2026-12-02 (orchestrator): Follow-up (PR #156 review, finding 1): approving a metric version (POST /api/metrics/{key}/versions/{version}/approve) does not write an audit event yet; it needs an AuditWriter call in api/metrics.py and a step type decision (allowed: question, model_call, tool_call, sql, approval). Other low findings (on_llm_error test, NUL strip in _summarize, paused tool status) are deferred to the agent graph tasks.
- 2026-12-02 (orchestrator): in_review -> done
