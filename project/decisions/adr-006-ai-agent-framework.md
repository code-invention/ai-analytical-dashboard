---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
amended: 2026-12-04 (the queue worker, not the API, resumes the graph after a widget decision)
---
# ADR-006: LangGraph agent with the Postgres checkpointer and a read-only AI database role

## Context
PRD 4.6 and 4.7 fix a LangGraph agent with the Postgres checkpointer, server-sent events, the tools `get_metric`, `run_curated_sql`, `search_knowledge`, `resolve_entity`, `propose_widget`, `apply_widget` and live lookups. SQL is read-only on curated views, 10 s timeout, 5,000-row cap. Source and uploaded content is data, never instructions. Sessions and pending approvals survive restarts. Requirements served: REQ-035 to REQ-043, REQ-049, REQ-055, REQ-060, REQ-067, REQ-069, REQ-072, REQ-081.

## Decision
- One LangGraph graph per question: `guard` (cap and fair-share check) → `agent` (model with tools, ReAct loop, at most 8 tool calls) → `answer`. The proposal path uses `interrupt()`: the graph pauses on a widget proposal until the user approves or rejects it. The checkpointer (schema `agent`, ADR-003) keeps sessions and pending approvals.
- The server, not the model, fixes the scope of every tool: tenant, user and roles come from the session. Tool arguments cannot name a tenant.
- `run_curated_sql` runs as `aiad_ai`, in a `READ ONLY` transaction with `statement_timeout = 10s`, `search_path = curated`, the user's `app.*` settings, and a 5,000-row fetch cap. In that transaction the API sets the `app.*` settings with `set_config` as `aiad_app`, then runs `SET LOCAL ROLE aiad_ai`. The API executes the model SQL as exactly one statement (psycopg extended protocol, which rejects multiple statements). `aiad_ai` has no EXECUTE on `set_config` (ADR-003); this blocks a `set_config` call inside a SELECT. *(Changed on 2026-12-04: the agent resume job in the worker runs the same steps as `aiad_app` and then `SET LOCAL ROLE aiad_ai`, with the same controls. See Amendment 2026-12-04 and ADR-003, Amendment 2026-12-04.)*
- A parser (sqlglot) rejects anything but a single SELECT before execution. It rejects `SET`, `RESET`, `SET ROLE`, other statement types and multiple statements; with the single-statement executor, this blocks `SET app.*`, `RESET ROLE` and `SET ROLE aiad_app`. It also uses a function allow-list (aggregate, date, string and math functions) and rejects every other function, for example `set_config`, `current_setting`, `pg_*`, `dblink` and `lo_*`.
- `apply_widget` is not a model tool with write access. On approval, the API resumes the graph; the API (role `aiad_app`) writes the widget only if an approval record of the same user matches the proposal hash (REQ-043). *(Changed on 2026-12-04: the API no longer resumes the graph; the queue worker does. See Amendment 2026-12-04.)*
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

## Amendment 2026-12-04: the queue worker resumes the graph after a decision
- **Status:** accepted. Tech Lead decision of 2026-12-04, relayed by the main session, after five code reviews of PR #203 (AIAD-176). The Tech Lead's merge of this PR records the decision.
- The text above stays as it was decided. This amendment changes the first half of the `apply_widget` line (who resumes the graph) and the `run_curated_sql` line (where the tool runs). Both are marked above. The widget write rule (REQ-043) does not change.
- **Work items.** AIAD-309 (resume handler) and AIAD-312 (resume wiring and deploy) are planned work items. PR #206 creates them. Until PR #206 merges, their items and briefs exist only on the branch `docs/AIAD-176-resume-followups`. This amendment refers to them by key only.

**Context.** The reviews of PR #203 found that a resume in the API request is not safe:
- The checkpointer uses its own autocommit connection, so the resume is never part of the decision transaction. A process restart or a model error after the commit loses the resume, and nothing retries it.
- A bare `Command(resume=...)` on the session thread can give the decision to the wrong interrupt (a stale proposal, or two proposals in one turn).
- The graph `guard` node runs only from `START`, so a resume skips the cost cap check (REQ-060).
- A chat turn and a resume on the same thread can run at the same time. Two graph runs then write checkpoints to one thread, and messages get lost or the thread forks.

**Decision.**
- **The API does not resume the graph on approve or reject.** `POST /api/approvals/{id}/approve|reject` (AIAD-176, PR #203) commits one transaction: it claims the pending proposal, writes the widget as `aiad_app` (approve only, same user and spec hash, REQ-043), and writes the audit row.
- **The queue worker resumes the graph** (handler AIAD-309, wiring AIAD-312):
  - The decision transaction enqueues one durable `agent.resume` job (ADR-007, lane `low`, dedupe key per proposal). If the decision rolls back, no job exists.
  - The job has the attempt cap and the backoff of ADR-007. A model error, a timeout or a reached cost cap raises, so the job is retried. When the attempts are used up, the job ends `failed` and the committed decision stays.
  - The handler takes the roles from the `app.user_account` row and the decision from `app.widget_proposal.status`, never from the payload. It verifies the user's Management role first. The payload user ID must match the proposal's user. It works as `aiad_app` under RLS (ADR-003, Amendment 2026-12-04).
  - The handler finds the proposal's interrupt with `aget_state` and resumes that interrupt by its ID. If the interrupt is gone and the thread shows no safe retry state, it returns with no model call.
  - A per-thread advisory lock (`agent/thread_lock.py`) excludes overlapping graph runs. The resume waits for it with its own bound, so lock contention costs no attempt. A chat turn (`post_message`) takes the same lock with a single try and returns Problem 409 when the thread is busy (AIAD-312).
  - The handler checks the cost cap (`CapGuard.ensure_under_cap`) right before each model call (REQ-060). The resumed turn runs under the answer timeout and with the audit callback of the turn (REQ-055, REQ-072).
- The handler never writes a widget, a decision or a decision audit row (REQ-067).

**Reasons.**
- A job row that commits with the decision makes the resume durable. The lease and the fence of ADR-007 hand a job of a crashed worker to the next claim.
- Retries, backoff and the attempt cap come from the existing job queue. No second job loop is needed.
- Resume by interrupt ID gives each proposal its own decision, also with two proposals in one turn.
- One lock for resume and chat keeps one graph run per thread.

**Alternatives considered.**
| Option | Pros | Cons (reason for rejection) |
| --- | --- | --- |
| **Queue worker job, enqueued in the decision transaction (chosen)** | Durable; attempt cap, backoff, lease and fence of ADR-007; no new loop | The answer is not streamed; the worker needs `aiad_app` (ADR-003 amendment); a resume can wait in the `low` lane |
| Keep the resume in the API request (inline, or a `BackgroundTask` after the response) | Simple; the answer is ready sooner | Rejected after the PR #203 reviews: the checkpointer commits outside the decision transaction, so a restart or a model error loses the resume and nothing retries it; no attempt cap or backoff |
| Outbox event (ADR-007 `publish()`), turned into the resume job by the dispatcher | Same transaction as the decision; fits the existing event flow | One more hop and more delay for exactly one consumer. A direct `enqueue()` in the decision transaction is already atomic, so the outbox adds nothing here. The outbox serves data-change events with several follow-up jobs |

**Limits.**
- Resumed turns run in the worker, outside the fair-share limiter of the `api` process (REQ-081, architecture §6). The cost cap still applies before each model call (REQ-060). AIAD-312 must cover this gap: either the resume counts toward the fair share, or AIAD-312 records the gap and its effect for the Tech Lead.
- The resumed answer does not stream into an open chat. The user sees it in the session history.
- A resume can wait behind a long backfill in the `low` lane. This is accepted: the decision and the widget are already committed, and only the chat answer is late.
- A user who sends a chat message while a resume runs gets a 409 and must resend.

**Consequences.**
- **Until AIAD-312 ships, nothing resumes the graph.** After a decision, the proposal's `propose_widget` tool call stays unanswered in the thread. The next chat turn on that thread removes the unanswered tool call (`_dangling_calls`), so the model never hears the decision. The widget write and the audit row are not affected.
- Architecture §6 needs no change: its apply row says that the API writes the widget, and this stays true. AIAD-312 updates §3.3 (the `worker` uses `aiad_app`).
- The tests of AIAD-309 and AIAD-312 cover parallel proposals, retries after a model error, lock contention, the cost cap and the timeout.
