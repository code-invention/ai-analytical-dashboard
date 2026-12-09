---
key: AIAD-347
type: bug
title: Audit input summaries hold the raw LangChain repr for questions and are
  empty for model calls after a tool call
status: done
parent: AIAD-67
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 4040
pr: "358"
---
Environment: dev; Dev eval runs of 2026-12-07, synthetic tenant `eval`, `app.audit_event`.

## Steps to reproduce
1. Ask the agent a question that calls a tool (for example the Dev eval run).
2. Read `app.audit_event.input_summary` of the run.

## Expected / Actual
Expected: the `question` row holds the question text; every `model_call` row has a summary that follows the audit content rules (question text, tool arguments, SQL; never the text of live lookup, knowledge or entity results; OQ-05, `docs/architecture.md` §6 and §9).
Actual: the `question` row holds the raw LangChain repr (`{"messages": ["content='...' additional_kwargs={} response_metadata={}"]}`), and `model_call` rows after a tool call have an empty `input_summary`.

Likely cause: `backend/src/aiad/audit/callback.py`: `_summarize(inputs)` in `on_chain_start` dumps the message objects with `default=str`; `_last_summarizable` returns the empty content of the AI tool-call message after an unaudited tool result.

Severity: major (the audit log of a Must requirement is unreadable for questions and partly empty)

Linked story: AIAD-67, requirement: REQ-055 (also REQ-056)

Brief: [docs/tasks/AIAD-347.md](../../tasks/AIAD-347.md). Risk: risk:high (audit content, personal data). Estimate: S. Sprint: 3 (Tech Lead 2026-12-07).

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): created from the IT Operations evidence of 2026-12-07 (relayed by the Orchestrator). risk:high: it decides which text enters the audit log (OQ-05). No sprint label; rank 4040.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: AIAD-347 goes into sprint 3. Label sprint-3 added.
- 2026-12-09 (orchestrator): Moved to ready by hand: no open dependency, and promote handles only the type task.
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09: PR #358
- 2026-12-09 (orchestrator): in_review -> done
