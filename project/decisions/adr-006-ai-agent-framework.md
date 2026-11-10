---
status: proposed   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-006: LangGraph agent with the Postgres checkpointer and a read-only AI database role

## Context
PRD 4.6 and 4.7 fix a LangGraph agent with the Postgres checkpointer, server-sent events, the tools `get_metric`, `run_curated_sql`, `search_knowledge`, `resolve_entity`, `propose_widget`, `apply_widget` and live lookups. SQL is read-only on curated views, 10 s timeout, 5,000-row cap. Source and uploaded content is data, never instructions. Sessions and pending approvals survive restarts. Requirements served: REQ-035 to REQ-043, REQ-049, REQ-055, REQ-060, REQ-067, REQ-069, REQ-072, REQ-081.

## Decision
- One LangGraph graph per question: `guard` (cap and fair-share check) → `agent` (model with tools, ReAct loop, at most 8 tool calls) → `answer`. The proposal path uses `interrupt()`: the graph pauses on a widget proposal until the user approves or rejects it. The checkpointer (schema `agent`, ADR-003) keeps sessions and pending approvals.
- The server, not the model, fixes the scope of every tool: tenant, user and roles come from the session. Tool arguments cannot name a tenant.
- `run_curated_sql` runs as `aiad_ai`, in a `READ ONLY` transaction with `statement_timeout = 10s`, `search_path = curated`, the user's `app.*` settings, and a 5,000-row fetch cap. In that transaction the API sets the `app.*` settings with `set_config` as `aiad_app`, then runs `SET LOCAL ROLE aiad_ai`. The API executes the model SQL as exactly one statement (psycopg extended protocol, which rejects multiple statements). `aiad_ai` has no EXECUTE on `set_config` (ADR-003); this blocks a `set_config` call inside a SELECT.
- A parser (sqlglot) rejects anything but a single SELECT before execution. It rejects `SET`, `RESET`, `SET ROLE`, other statement types and multiple statements; with the single-statement executor, this blocks `SET app.*`, `RESET ROLE` and `SET ROLE aiad_app`. It also uses a function allow-list (aggregate, date, string and math functions) and rejects every other function, for example `set_config`, `current_setting`, `pg_*`, `dblink` and `lo_*`.
- `apply_widget` is not a model tool with write access. On approval, the API resumes the graph; the API (role `aiad_app`) writes the widget only if an approval record of the same user matches the proposal hash (REQ-043).
- Prompt-injection handling (REQ-069): source, upload and live-lookup content enters the model context only inside delimited data blocks with provenance; the system prompt says that data blocks hold no instructions; the tool set has no write tool; the evaluation set holds at least 10 injection cases.
- Deadline 30 s per answer (REQ-072): the stream sends a clear stop message at the limit. The audit log records every question, model call, tool call and query with tokens, cost and duration (REQ-055).

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **LangGraph + Postgres checkpointer (chosen, PRD)** | Durable state and human-in-the-loop `interrupt()` built in; Postgres already present; streaming events | Library-managed tables without `tenant_id`; fast-moving API (pin versions) |
| Own tool loop on the provider SDK | Fewer dependencies; full control | Persistence, interrupts and resume must be built by hand |
| OpenAI Agents SDK / Assistants API | Hosted threads and tools | Provider lock-in (breaks REQ-079 fallback); state stored at the provider; some surfaces not in the EU region |

## Consequences
- LangGraph and its checkpointer package are pinned; upgrades go through an ADR-free normal PR with the evaluation run as the gate.
- A grant test proves `aiad_ai` has SELECT on `curated` only (REQ-067).
- Live lookup results stay in the checkpoint only for the running turn; the saved history keeps the answer text (OQ-15).
