# AIAD-347: Audit input summaries hold the raw LangChain repr for questions and are empty for model calls after a tool call

**Story:** AIAD-67 · **Requirement IDs:** REQ-055, REQ-056 · **Labels:** backend · **Estimate:** S · **Sprint:** not planned (the Tech Lead decides)
**Risk:** risk:high — The audit log holds questions, tool arguments and SQL about business and personal data; the fix decides which text enters `app.audit_event` (personal data, OQ-05). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-347-audit-input-summary` off `development`

## Goal
Every audit row has a readable input summary that follows the audit content rules: the question row holds the question text, and a model-call row is never empty and never holds the text of an unaudited tool result.

## Context
- Evidence (IT Operations, 2026-12-07, relayed by the Orchestrator; Dev, synthetic tenant `eval`):
  - `app.audit_event.input_summary` of `step_type = 'question'` stores the raw LangChain repr, for example `{"messages": ["content='...' additional_kwargs={} response_metadata={}"]}`.
  - `model_call` rows after a tool call have an empty `input_summary`.
- Code: `backend/src/aiad/audit/callback.py`.
  - `on_chain_start` (root run) writes the question row with `_summarize(inputs)`. `inputs` is `{"messages": [HumanMessage(...)]}` (`agent/graph.py`, `ask`; the chat path in `api/chat.py` sends the same shape), and `json.dumps(..., default=str)` turns the message into its repr.
  - `on_chat_model_start` uses `_last_summarizable(messages[-1])`. It skips the results of `UNAUDITED_RESULTS` (live lookups, `search_knowledge`, `resolve_entity`) and returns the content of the next message. After such a tool call that message is the `AIMessage` with the tool calls, whose content is usually empty. Confirm this, and check the case of audited tools (`get_metric`, `run_curated_sql`) too.
  - `MAX_SUMMARY` (2000 characters) in `backend/src/aiad/audit/writer.py`.
- Audit content rules:
  - `docs/architecture.md`, PII inventory row "Audit entries (user, input summary with question text, tool arguments and SQL, tool name, tokens, cost)", and the audit design (§6, "Audit (REQ-055)").
  - OQ-05 (`docs/architecture.md`, open questions table): Admins without Management see metadata only; question, SQL and result text only for Management of the same tenant. This task does not change who sees what.
  - The `UNAUDITED_RESULTS` rule in `callback.py`: the text of live lookup, knowledge search and entity resolution results never enters a summary.
- Tests: `backend/tests/audit/test_audit.py`, `test_audit_request_id.py`, `test_refused_calls.py`.

## Constraints
- The question row holds the question text only (no message class, no metadata), cut at `MAX_SUMMARY`.
- A `model_call` row is never empty. It never holds the text of an unaudited tool result. Pick one rule, for example "the latest summarisable content, skipping empty AI tool-call messages, else the question text", or "the names of the tool results the model received", and write the reason in the PR.
- No migration and no rewrite of existing rows; old rows age out with the 12-month retention (REQ-082).
- No change to the access rules (OQ-05) or to the refusal rows (`refused:<reason>`).
- Synthetic data only. No secret in tests, logs or the PR.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- The admin audit screen and API.
- The eval failures (AIAD-343) and the answer language (AIAD-346).
- Anything else; note it as a comment on the item.

## Done when
- [ ] Given a question, when the agent answers, then the `question` row's `input_summary` is the question text (REQ-055).
- [ ] Given a model call after a `resolve_entity`, `search_knowledge` or live lookup result, then its `input_summary` is not empty and holds no text of that result (REQ-055, REQ-056).
- [ ] Given a model call after a `get_metric` or `run_curated_sql` result, then its `input_summary` follows the same rule (REQ-055).
- [ ] The existing audit tests pass; new tests carry the requirement ID in the name and `@pytest.mark.req(...)`.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/audit tests/agent`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (risk:high, ADR-014).
- [ ] Item AIAD-347 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
