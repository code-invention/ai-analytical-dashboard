---
key: AIAD-144
type: task
title: Build the provider-agnostic model layer for OpenAI and Azure OpenAI
status: done
parent: AIAD-91
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1410
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/48
---
## Goal
`aiad.ai_provider` exposes `chat()`, `chat_stream()` and `embed()` with adapters `openai` and `azure_openai` chosen by `AI_PROVIDER`; every call sends `store=false`, returns token counts, and computes cost from `AI_PRICE_TABLE`.

Brief: [docs/tasks/AIAD-144.md](../../tasks/AIAD-144.md) · Requirements: REQ-079, REQ-059 · Sprint: 1 · Branch: `feat/AIAD-144-provider-agnostic-model-layer`

## Areas likely touched
- `backend/src/aiad/ai_provider/base.py`, `ai_provider/openai.py`, `ai_provider/azure.py`, `ai_provider/pricing.py`
- `backend/tests/ai_provider/test_contract.py`

## Acceptance checks
- Given the same contract test suite, when it runs with `AI_PROVIDER=openai` and with `azure_openai` (both mocked), then all tests pass without code changes (REQ-079).
- Given a call, when it returns, then usage tokens and cost are present.
- Given any `chat()`, `chat_stream()` or `embed()` call with either adapter, when it is sent, then the request payload has `store=false`; a contract test with a mocked provider asserts the sent payload (REQ-079; handover from AIAD-103).
- Given the chosen chat, small and embedding models and the endpoints the adapter calls, when the PR is opened, then the PR records the EU-eligibility check for each of them against OpenAI's current EU residency list, with the date of the check (ADR-005 amendment, REQ-079).
- Given `AI_PRICE_TABLE`, when it computes the cost for a model released on or after 2026-03-05, then the cost is 1.1 times the global rate; for an older model (for example `text-embedding-3-small`) it is the global rate. A unit test asserts both cases (REQ-059).
- Given the settings, when `OPENAI_BASE_URL` is missing with `AI_PROVIDER=openai`, then the app fails fast at start-up with a clear error; no host is hard-coded in the package (a test asserts both) (ADR-005 amendment, REQ-079).

## Dependencies
- AIAD-104

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): risk:medium -> risk:high: personal data (AIAD-230, PR #6 review)
- 2026-11-11 (orchestrator): store=false payload check added to the acceptance checks (handover from AIAD-103; PR #7 review finding 1)
- 2026-11-16: Tech Lead decision 2026-11-16: OpenAI EU projects (ADR-005 amendment); EU constraint added to the brief.
- 2026-11-16: Decision PR #43 prepares the brief before the build branch (Orchestrator, 2026-11-16).
- 2026-11-16: Decision PR #43 merged at 1fdf13c (OpenAI EU projects, ADR-005 amendment); the build branch is still to come.
- 2026-11-17 (backend-engineer): backlog -> in_progress
- 2026-11-17 (orchestrator): in_progress -> in_review
- 2026-11-17 (claude-code): Dev and Staging models (EU list checked 2026-11-17): chat gpt-5.4-2026-03-05, small gpt-5.4-mini-2026-03-17, embedding text-embedding-3-small; store=false on embeddings returns 200 on the EU endpoint (IT Operations, Dev).
- 2026-11-17 (claude-code): in_review -> done
