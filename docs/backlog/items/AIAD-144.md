---
key: AIAD-144
type: task
title: Build the provider-agnostic model layer for OpenAI and Azure OpenAI
status: backlog
parent: AIAD-91
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1410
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

## Dependencies
- AIAD-104

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): risk:medium -> risk:high: personal data (AIAD-230, PR #6 review)
- 2026-11-11 (orchestrator): store=false payload check added to the acceptance checks (handover from AIAD-103; PR #7 review finding 1)
- 2026-11-16: Tech Lead decision 2026-11-16: OpenAI EU projects (ADR-005 amendment); EU constraint added to the brief.
