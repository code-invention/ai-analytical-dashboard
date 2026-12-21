---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
amended: 2026-12-04 (the queue worker, not the API, resumes the graph after a widget decision); 2026-12-07 (one widget proposal per agent turn, AIAD-309); 2026-12-18 (change sets, charts in answers and "Add to dashboard", AIAD-521)
---
# ADR-006: LangGraph agent with the Postgres checkpointer and a read-only AI database role

## Context
PRD 4.6 and 4.7 fix a LangGraph agent with the Postgres checkpointer, server-sent events, the tools `get_metric`, `run_curated_sql`, `search_knowledge`, `resolve_entity`, `propose_widget`, `apply_widget` and live lookups. SQL is read-only on curated views, 10 s timeout, 5,000-row cap. Source and uploaded content is data, never instructions. Sessions and pending approvals survive restarts. Requirements served: REQ-035 to REQ-043, REQ-049, REQ-055, REQ-060, REQ-067, REQ-069, REQ-072, REQ-081. *(Changed on 2026-12-18: `propose_changes` replaces `propose_widget`, and the tools `read_dashboards` and `show_chart` are new. See Amendment 2026-12-18.)*

## Decision
- One LangGraph graph per question: `guard` (cap and fair-share check) → `agent` (model with tools, ReAct loop, at most 8 tool calls) → `answer`. The proposal path uses `interrupt()`: the graph pauses on a widget proposal until the user approves or rejects it. *(Changed on 2026-12-18: a proposal is a change set, and a new message of the user also closes an open proposal. See Amendment 2026-12-18.)* The checkpointer (schema `agent`, ADR-003) keeps sessions and pending approvals.
- The server, not the model, fixes the scope of every tool: tenant, user and roles come from the session. Tool arguments cannot name a tenant. *(Changed on 2026-12-04: in a resumed turn, the tenant comes from the job, and the user and roles come from the user's `app.user_account` row, not from a login session. See Amendment 2026-12-04.)*
- `run_curated_sql` runs as `aiad_ai`, in a `READ ONLY` transaction with `statement_timeout = 10s`, `search_path = curated`, the user's `app.*` settings, and a 5,000-row fetch cap. In that transaction the API sets the `app.*` settings with `set_config` as `aiad_app`, then runs `SET LOCAL ROLE aiad_ai`. The API executes the model SQL as exactly one statement (psycopg extended protocol, which rejects multiple statements). `aiad_ai` has no EXECUTE on `set_config` (ADR-003); this blocks a `set_config` call inside a SELECT. *(Changed on 2026-12-04: the agent resume job in the worker runs the same steps as `aiad_app` and then `SET LOCAL ROLE aiad_ai`, with the same controls. See Amendment 2026-12-04 and ADR-003, Amendment 2026-12-04.)*
- A parser (sqlglot) rejects anything but a single SELECT before execution. It rejects `SET`, `RESET`, `SET ROLE`, other statement types and multiple statements; with the single-statement executor, this blocks `SET app.*`, `RESET ROLE` and `SET ROLE aiad_app`. It also uses a function allow-list (aggregate, date, string and math functions) and rejects every other function, for example `set_config`, `current_setting`, `pg_*`, `dblink` and `lo_*`.
- `apply_widget` is not a model tool with write access. On approval, the API resumes the graph; the API (role `aiad_app`) writes the widget only if an approval record of the same user matches the proposal hash (REQ-043). *(Changed on 2026-12-04: the API no longer resumes the graph; the queue worker does. See Amendment 2026-12-04.)* *(Changed on 2026-12-18: the rule of the approval record and the hash applies to change sets. "Add to dashboard" writes a widget without an approval record. See Amendment 2026-12-18.)*
- Prompt-injection handling (REQ-069): source, upload and live-lookup content enters the model context only inside delimited data blocks with provenance; the system prompt says that data blocks hold no instructions; the tool set has no write tool; the evaluation set holds at least 10 injection cases.
- Deadline 30 s per answer (REQ-072): the stream sends a clear stop message at the limit. *(Changed on 2026-12-04: a resumed turn has no stream. At the limit it records an error and the job is retried. See Amendment 2026-12-04.)* The audit log records every question, model call, tool call and query with tokens, cost and duration (REQ-055). *(Changed on 2026-12-18: a run of the saved AI query of a widget writes no audit row. See ADR-012, Amendment 2026-12-18.)*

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
- The text above stays as it was decided. This amendment changes four lines, each marked above: the scope line (where tenant, user and roles come from in a resumed turn), the `run_curated_sql` line (where the tool runs), the first half of the `apply_widget` line (who resumes the graph) and the deadline line (a resumed turn has no stream). The widget write rule (REQ-043) does not change. *(Changed on 2026-12-18: one exception, "Add to dashboard". See Amendment 2026-12-18.)*
- **Work items.** PR #206 created AIAD-309 (resume handler) and AIAD-312 (resume wiring and deploy). Their briefs are withdrawn. New briefs follow this amendment and ADR-003, Amendment 2026-12-04.

**Context.** The reviews of PR #203 found that a resume in the API request is not safe:
- The checkpointer uses its own autocommit connection, so the resume is never part of the decision transaction. A process restart or a model error after the commit loses the resume, and nothing retries it.
- A bare `Command(resume=...)` on the session thread can give the decision to the wrong interrupt (a stale proposal, or two proposals in one turn). *(Changed on 2026-12-07: one widget proposal per turn. See Amendment 2026-12-07.)*
- The graph `guard` node runs only from `START`, so a resume skips the cost cap check (REQ-060).
- A chat turn and a resume on the same thread can run at the same time. Two graph runs then write checkpoints to one thread, and messages get lost or the thread forks.

**Decision.**
- **The API does not resume the graph on approve or reject.** `POST /api/approvals/{id}/approve|reject` (AIAD-176, PR #203) commits one transaction: it claims the pending proposal, writes the widget as `aiad_app` (approve only, same user and spec hash, REQ-043), and writes the audit row. *(Changed on 2026-12-18: approve writes a change set of 1 to 12 steps, and it refuses when the dashboard is no longer in the state of the preview. See Amendment 2026-12-18.)*
- **The queue worker resumes the graph** (handler AIAD-309, wiring AIAD-312):
  - The decision transaction enqueues one durable `agent.resume` job (ADR-007, lane `low`, dedupe key per proposal). If the decision rolls back, no job exists.
  - The job has the attempt cap and the backoff of ADR-007. A model error or a timeout raises, so the job is retried. When the attempts are used up, the job ends `failed` and the committed decision stays.
  - **A reached cost cap does not retry.** The handler ends the job (`done`) without a model call and logs `agent_resume_capped`. It does not reschedule the job after the month boundary. The committed decision and widget stay; the turn is not resumed (see Consequences).
  - **Timeouts.** A resumed turn has no stream, so no stop message reaches the user (REQ-072). At the answer timeout, the handler records an error and raises, so the job is retried. `max_attempts` bounds repeated timeouts. The audit callback records the model calls of every attempt, so every attempt counts toward the tenant's AI usage and cost cap (REQ-055, REQ-060).
  - The handler takes the roles from the `app.user_account` row and the decision from `app.widget_proposal.status`, never from the payload. It verifies the user's Management role first. The payload user ID must match the proposal's user. It works as `aiad_app` under RLS (ADR-003, Amendment 2026-12-04).
  - The handler finds the proposal's interrupt with `aget_state` and resumes that interrupt by its ID.
  - **Safe retry state.** If the interrupt is gone, the handler continues the turn from the checkpoint only when all of these hold:
    - the proposal's resumed `ToolMessage` is in the thread;
    - no AI reply and no `HumanMessage` follow that `ToolMessage`;
    - no interrupt is pending on the thread;
    - `state.next` is not empty.

    In every other case, it returns with no model call.
  - A per-thread advisory lock excludes overlapping graph runs. AIAD-334 adds it as a new module, `agent/thread_lock.py`. The resume waits for the lock with its own bound, so a wait within the bound costs no attempt. When the bound runs out, the handler raises, and this counts as one attempt (retry with the backoff of ADR-007). A chat turn (`post_message`) takes the same lock with a single try and returns Problem 409 when the thread is busy (AIAD-312).
  - The handler checks the cost cap (`CapGuard.ensure_under_cap`) right before each model call (REQ-060). If the cap is reached, the job ends as stated above. The resumed turn runs under the answer timeout and with the audit callback of the turn (REQ-055, REQ-072).
- The handler never writes a widget, a decision or a decision audit row (REQ-067).

**Reasons.**
- A job row that commits with the decision makes the resume durable. The lease and the fence of ADR-007 hand a job of a crashed worker to the next claim.
- Retries, backoff and the attempt cap come from the existing job queue. No second job loop is needed.
- Resume by interrupt ID gives each proposal its own decision, also with two proposals in one turn. *(Changed on 2026-12-07: one widget proposal per turn. See Amendment 2026-12-07.)*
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
- **Until AIAD-312 ships, nothing resumes the graph.** After a decision, the proposal's `propose_widget` tool call stays unanswered in the thread. The next chat turn on that thread removes the unanswered tool call (`_dangling_calls`), so the model never hears the decision. The widget write and the audit row are not affected. The same applies to a job that ends because the cost cap is reached.
- Architecture follow-ups for AIAD-312:
  - §1.2 (container diagram): the `worker` also runs the agent resume.
  - §2: the "Agent (inside `api`)" row and the `worker` row; the agent also runs in the `worker` for the resume job.
  - §3.3: `worker` in the "Used by" column of the `aiad_app` row.
  - §6: the fair-share note (the limiter runs in the `api` process; resumed turns run in the `worker`). The apply row stays true: the API writes the widget.
- AIAD-312 must add a REQ-081 check for resumed turns (see Limits).
- The tests of AIAD-309 and AIAD-312 cover parallel proposals, retries after a model error, lock contention, the cost cap (the job ends without a model call), repeated timeouts up to `max_attempts`, and the audit rows of every attempt. *(Changed on 2026-12-07: one widget proposal per turn. See Amendment 2026-12-07.)*

## Amendment 2026-12-07 (AIAD-309): one widget proposal per agent turn
- **Status:** accepted. Tech Lead decision of 2026-12-05, option (a), relayed by the main session on 2026-12-07. The Tech Lead's merge of this PR records the decision. The move of two AIAD-309 tests to AIAD-341 is a separate Tech Lead decision of the same date (see "Changes to the Amendment 2026-12-04").
- **Context.** The AIAD-309 work in progress found a design gap, which went to the Tech Lead before the decision of 2026-12-05. LangGraph 1.2.25 holds only one pending interrupt for two `propose_widget` calls of one AI message. The second interrupt appears only after the first one is resumed, and at that time the first `ToolMessage` is not yet in the checkpoint. So the handler cannot give each of two proposals of one turn its own decision, as the Amendment 2026-12-04 expected ("Resume by interrupt ID gives each proposal its own decision, also with two proposals in one turn").
- **Decision.** An agent turn holds at most one widget proposal. A turn starts at the user's message and ends with the final answer. It includes the part that the resume job runs after a decision.
  - `propose_widget` refuses a call when an earlier call counts as the turn's proposal. A refused call creates no proposal row and no interrupt. Its result is a tool error that tells the model that only one widget proposal per turn is allowed and that the user can ask for the next widget in a new message.
  - **Which earlier calls count.** The tool reads the thread messages after the last user message, not a counter, so it gives the same answer when it runs again on resume. An earlier `propose_widget` call counts when it has no `ToolMessage` yet (for example a pending interrupt) or a `ToolMessage` that is not an error. A call with an error result (an invalid spec, an unknown `target_widget_id`, or a refusal) does not count, so the model can correct the spec and call again (REQ-042). The current call (the same `tool_call_id`) never counts. In one AI message, only the calls before the current one count. *(Changed on 2026-12-18: `propose_changes` has no `target_widget_id`; each step names its `widget_id`. See Amendment 2026-12-18.)*
  - **Accepted edge case.** In one AI message, an invalid call 1 followed by a valid call 2: when call 2 runs, the error result of call 1 is not in the thread yet, so call 2 is refused. Both results are errors, so neither counts, and the model can send the corrected call in its next step of the same turn. This is accepted.
  - So the resumed part creates no new proposal and no new interrupt.
- **Changes to the Amendment 2026-12-04.**
  - The Context line "a bare `Command(resume=...)` ... can give the decision to the wrong interrupt (a stale proposal, or two proposals in one turn)": the stale-proposal case stays true; two proposals in one turn no longer occur.
  - The reason "Resume by interrupt ID gives each proposal its own decision, also with two proposals in one turn" now reads: resume by interrupt ID gives the decision to the one proposal of the turn and never to a stale proposal.
  - The consequence "The tests of AIAD-309 and AIAD-312 cover parallel proposals" now reads: the tests cover the refusal of a second proposal in one turn. The handler tests for retries, lock contention and the cost cap stay. The `process()`-based timeout and audit tests (REQ-072, REQ-055) move to the follow-up item AIAD-341, which depends on AIAD-309 (Tech Lead, 2026-12-05).
- **Reasons.** One proposal per turn fits the approval card in the chat (one decision at a time). It removes the gap without a dependency on undocumented LangGraph behaviour for several interrupts from one AI message.
- **Alternatives considered.** Two proposals in two turns was rejected earlier: the `guard` node of the second turn removes the unanswered `propose_widget` call of the first turn. A handler that resumes the second interrupt after the first one depends on the gap described above.
- **Consequences.**
  - A user who asks for two widgets in one message gets one proposal and asks again for the next one.
  - AIAD-309 is delivered in two PRs (Tech Lead, 2026-12-07). PR 1 implements the refusal and its tests and updates the `propose_widget` row in `docs/architecture.md`; it merges after this amendment. PR 2 carries the resume handler, the updated AIAD-309 brief and Log, and the new item AIAD-341.
  - Follow-up: the user-visible limit ("one widget proposal per message") goes into the user guide with the chat widget proposals (tech-writer, end of sprint). REQ-042 does not change.

## Amendment 2026-12-18 (AIAD-521): change sets, charts in answers and "Add to dashboard"
- **Status:** proposed. The Tech Lead's merge of this PR accepts it (Tech Lead merge path). Tech Lead decisions of 2026-12-18 in the main session: the chat builds dashboards from the Chat page (no chat panel on the dashboard page); a preview comes first, then Apply saves. One rule below is not a decision of that session: the main session proposed the rule for "Add to dashboard". The code is in PR #445. This PR merges first, then PR #445.
- **Context.** One proposal held one widget for one existing dashboard, and only in a chat that the user opened from that dashboard. The user could not ask for a new dashboard or for several changes in one answer. An answer was text only: no tool sent a chart.
- **Decision.**
  - **`propose_changes` replaces `propose_widget`.** A proposal is a change set: 1 to 12 steps (add, change, remove, move) for one own dashboard of the user, or for a new dashboard with a title. The tool `read_dashboards` gives the model the dashboards and widgets of the user with their IDs. Every chat has both tools. The rule of the Amendment 2026-12-07 stays: one proposal for each agent turn.
  - **Preview, then Apply.** A change set with one step shows its widget on the card in the chat. A change set with several steps links to a preview page, which shows the dashboard after the change set with live data. `GET /api/approvals/{id}/preview` computes it and stores nothing.
  - **Apply writes every step or nothing.** The API (role `aiad_app`) writes only when the user is the user who got the proposal, the approval carries the stored hash, and the dashboard is still in the state of the preview (a hash over its widgets). Apply holds the row of the dashboard for its transaction, and so does every other write to the widgets of a dashboard. The model still has no write tool. The exception for "Add to dashboard" is under Consequences.
  - **A new message closes an open proposal.** The call then stays in the thread with a result, so the model changes its draft and does not start from nothing.
  - **`show_chart`** (REQ-035)**.** The model can show a chart or a table below its answer, from a widget spec on a metric or on an AI query (ADR-012, Amendment 2026-12-18). Nothing is saved. The record of the chart is the tool result in the checkpoint; its ID is the ID of the tool call.
  - **"Add to dashboard" needs no proposal** (REQ-035)**.** *(Proposed by the main session on 2026-12-18; accepted only by the Tech Lead's merge of this PR.)* The user selects the button under a chart, and then an own dashboard or a new dashboard with a title. That action of the user is the approval. The request names the chart only. The server reads the spec and the SQL from the checkpoint of the user's own thread, runs the SQL checks again, writes the widget as `aiad_app` and writes one audit row in the same transaction.
- **Reasons.** A change set fits the request "build me a dashboard for X": one decision for one result that the user sees first. The state hash gives the user exactly the dashboard of the preview, or a refusal. For "Add to dashboard", a proposal would ask the user to confirm an action that the user started a moment before, for a chart that is already on the screen.
- **Alternatives considered.**
  - One proposal for each widget: rejected. A dashboard with six widgets needs six turns.
  - Apply at once with an Undo: rejected by the Tech Lead (2026-12-18). Nothing changes without the OK of the user.
  - "Add to dashboard" through a change-set proposal: rejected in the proposal of the main session, for the reason above. The Tech Lead's merge of this PR accepts that rejection. It stays possible: the user can ask the AI to add the chart, and gets a proposal.
- **Consequences.**
  - A pending proposal of the kind before can no longer be decided. Migration 0064 closes it as rejected, with an audit row.
  - `apply_widget` in the Context and the Decision above now reads: the server-side apply of a change set. `propose_widget` in the Amendments 2026-12-04 and 2026-12-07 now reads `propose_changes`.
  - **One exception to the write rule of the Decision above.** That rule (the API writes a widget only if an approval record of the same user matches the proposal hash, REQ-043) applies to change sets. "Add to dashboard" writes a widget without an approval record and without a hash. There, the request of the user is the approval, and the server reads the spec and the SQL only from the checkpoint of the user's own thread.
  - REQ-042 and REQ-043 change in PR #445 (`docs/requirements.md`, notes of 2026-12-18).
  - Open: the evaluation set did not run with the real model for the prompt rules 13 and 14 and the new tool descriptions.
