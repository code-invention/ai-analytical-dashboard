# AIAD-303: Decide how to audit refused agent tool calls, then implement it

**Story:** AIAD-67 · **Requirement IDs:** REQ-055 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:medium — The Tech Lead set risk:medium explicitly on 2026-12-04 (relayed by the main session), although AIAD-160 and AIAD-168 were risk:high. Changes what the audit trail records for the agent. Option A1 adds no migration, no auth logic, no new personal data and no config.
**Depends on:** AIAD-168 (agent guards, PR #192, done), AIAD-160 (audit callback, done)
**Branch:** `feat/AIAD-303-audit-refused-tool-calls` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)
**Origin:** PR #192 (AIAD-168) review, finding 4. Tech Lead request of 2026-12-03.

**Decision (2026-12-04): option A1, marker-only summary.** The Tech Lead decision is in the Log of `docs/backlog/items/AIAD-303.md`. One `app.audit_event` row per refused call with the existing schema: `status = failed`, step type `tool_call` (`sql` for `run_curated_sql`), `tool_name` validated against `[A-Za-z0-9_.-]{1,64}` or stored as `unknown`, `input_summary` exactly `refused:not_in_allowlist` or `refused:sensitive_sql`, no refused SQL text. No migration, no log-event change. The options table below is kept as background only.

## This is a decision task first (decided: A1)
This task needs a Tech Lead decision before any code. The planner does not decide it.

1. The Orchestrator gives the options below to the Tech Lead and records the answer in the Log of `docs/backlog/items/AIAD-303.md` (for example `2026-12-05 (orchestrator): Tech Lead decision: option A1`).
2. If the decision is A2, the audit model changes. Then the solution architect writes an ADR (or an amendment to ADR-006) in `project/decisions/`. That path is a Tech Lead merge path, so the ADR goes in its own PR that the Tech Lead merges. The implementation PR starts after that merge.
3. **Engineer: before you write code, read the Log of the item. If it has no recorded Tech Lead decision, stop and report to the Orchestrator. Do not pick an option yourself.**

## Goal
When the agent guard refuses a tool call, a durable record shows who asked, in which tenant and request, which tool the model asked for, and why the guard refused it. The record holds no answer text and no question text beyond what the audit log already holds today (REQ-055, OQ-05).

## Context
- The refusal path today:
  - `backend/src/aiad/agent/graph.py`, `build_graph` → `allowed(c)`: a call is refused if its name is not in the fixed tool set, or if it is a `run_curated_sql` call whose `sql` argument names sensitive data (`names_sensitive_data` in `backend/src/aiad/agent/sql_guard.py`).
  - `run_tools` (same file) answers each refused call with `ToolMessage(NOT_ALLOWED, ..., status="error")`. Refused calls never reach the `ToolNode`. So `on_tool_start` and `on_tool_end` of the audit callback never fire, and **no audit row records the refusal**.
  - The two refusal reasons are different: `not_in_allowlist` (tool name outside the fixed set) and `sensitive_sql` (`run_curated_sql` with a sensitive identifier). Keep them apart in the record.
- The audit path today:
  - `backend/src/aiad/audit/callback.py` (`AuditCallback`): one row per question, model call, tool call and SQL query. `run_curated_sql` is step type `sql`; other tools are `tool_call`. Results of `UNAUDITED_RESULTS` tools never enter a summary.
  - `backend/src/aiad/audit/writer.py` (`AuditEvent`, `AuditWriter`): `StepType = question|model_call|tool_call|sql|approval`, `Status = ok|failed|stopped`, `MAX_SUMMARY = 2000`.
  - `backend/migrations/versions/0025_audit_event.py`: `app.audit_event` has CHECK constraints on `step_type` and `status` with exactly these values. `tool_name` must not be empty. The table is append-only for `aiad_app` (INSERT and SELECT only).
  - `docs/architecture.md` §6 "Audit (REQ-055)" and the PII inventory row "Audit entries" (OQ-05: Admins without Management see metadata only).
- The structured log today: `backend/src/aiad/logging.py`. Only keys in `ALLOWED_FIELDS` reach stdout, and each string value must match the pattern of its key in `_STRING_FIELDS`. `tool_name` and a refusal reason are not allowed keys yet. Tests: `backend/tests/test_logging.py`.
- REQ-055 (`docs/requirements.md`, `### REQ-055`): "the audit log has one entry for the question and one per tool call and query". A refused call is a tool call that the model made. Whether it counts for this criterion is part of the decision.

## Options for the Tech Lead
| Option | What it records | Schema change | Pros | Cons |
|---|---|---|---|---|
| **A1** Audit row, existing schema | One `app.audit_event` row per refused call: step type `tool_call` (or `sql` for `run_curated_sql`), `tool_name` = the requested name, `status = failed`, `input_summary` starts with a fixed marker such as `refused:not_in_allowlist` or `refused:sensitive_sql` | None | Visible in the Admin audit screen (REQ-056) and filterable by tool; meets "one per tool call" of REQ-055 literally; 12-month retention (REQ-082) | A refusal looks like a failure in status counts; the reason sits in the summary text, not in a column |
| **A2** Audit row, new status | Same as A1, but `status = refused` | Migration: widen the `status` CHECK of `app.audit_event` (and `Status` in `writer.py`); ADR amendment | Clean semantics; queries and the Admin screen can filter refusals | `risk:high` (data migration); an ADR PR first; the REQ-056 screen and usage queries must accept the new status |
| **B** Structured log event only | One log event `agent.tool_call_refused` with `request_id`, `tenant_id`, `user_id`, plus new allow-listed keys `tool_name` and `reason` | None (a change to `ALLOWED_FIELDS` and `_STRING_FIELDS` in `aiad/logging.py`) | No audit content change; no question, SQL or answer text by construction | Not in the Admin audit screen; log retention is the Docker log rotation, not 12 months; REQ-055 "one per tool call" is arguably not met |
| **C** A1 and B | Both | As A1 and B | Audit trail and operational alerting | Two code paths; a slightly larger PR |

Points that apply to every audit-row option (A1, A2, C):
- **Tool name from the model.** The requested name comes from the model, so it is untrusted text. Store it only if it matches `[A-Za-z0-9_.-]{1,64}`; else store `unknown`. Never put it in a log event unless it matches the `tool_name` pattern.
- **Summary content.** Decide with the option whether the summary holds the call arguments (like an allowed call does today, which shows the refused SQL to Management only per OQ-05) or only the fixed marker. The planner's default for the brief is **marker only**: it records the fact and the reason, and it stores no refused SQL text.
- **Wiring.** Keep `graph.py` free of an audit import. A suggested seam: in `run_tools`, call `adispatch_custom_event("aiad_tool_refused", {"tool": ..., "reason": ...}, config=config)` (from `langchain_core.callbacks`) for each refused call, and let `AuditCallback.on_custom_event` write the row. Check that the pinned `langchain-core` supports it. If not, choose another seam and explain it in the PR.
- Tokens, cost and duration are 0 for a refused call. A failed audit write fails the run, the same as for every other audit row (`raise_error = True`).

## Files to change (after the decision)
- `backend/src/aiad/agent/graph.py` (`run_tools`, refusal path), `backend/tests/agent/test_graph.py` or `backend/tests/agent/test_injection.py`.
- `backend/src/aiad/audit/callback.py`, `backend/tests/audit/test_audit.py`.
- Not changed (option A1): `backend/src/aiad/audit/writer.py`, migrations, `backend/src/aiad/logging.py`.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/`, `deploy/`, `eval/cases/`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- No question text, answer text, tool result or SQL text in a log event (REQ-070, REQ-077). Add a key to `ALLOWED_FIELDS` only with a strict pattern in `_STRING_FIELDS`.
- Do not weaken the guard: a refused call must still never run, and the model must still get `NOT_ALLOWED`.
- Do not change the RLS policies, grants or append-only rules of `app.audit_event`.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency.

## Out of scope
- The Admin audit screen (REQ-056) and AI usage queries (REQ-059). Note gaps as a comment on the item.
- Refusals by the cap guard (`guard` node, REQ-060). They end the turn before any tool call and are not part of this task.
- Changes to the allowlist or the sensitive-name rule.

## Done when
- [ ] The Tech Lead decision (option A1, marker-only) is in the Log of `docs/backlog/items/AIAD-303.md` (done 2026-12-04).
- [ ] Given a model call to a tool outside the fixed set, when `run_tools` runs, then the tool does not run, the model gets `NOT_ALLOWED`, and exactly one `app.audit_event` row whose `input_summary` starts with `refused:` exists for that call, with `status = failed`, `step_type = tool_call`, `tool_name` = the requested name, `input_summary` exactly `refused:not_in_allowlist`, and the tenant, the user and the request ID (REQ-055).
- [ ] Given a `run_curated_sql` call that names a sensitive column, when `run_tools` runs, then the query does not run and exactly one row whose `input_summary` starts with `refused:` exists, with `status = failed`, `step_type = sql`, `tool_name = run_curated_sql` and `input_summary` exactly `refused:sensitive_sql`. No row holds the SQL text.
- [ ] Given a turn with one allowed and one refused call, when it ends, then the allowed call has its normal audit row and the refused call has exactly one row whose `input_summary` starts with `refused:`, with `tool_name` = the requested name.
- [ ] Given a requested tool name with characters outside `[A-Za-z0-9_.-]` or longer than 64 characters, when it is recorded, then the row stores `tool_name = unknown`.
- [ ] Tests: pytest; names contain REQ-055. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-055")`), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_graph.py tests/agent/test_injection.py tests/audit/test_audit.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-303 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
