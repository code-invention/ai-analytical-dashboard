# AIAD-346: English questions are answered in Dutch or German by the agent on Dev

**Story:** AIAD-47 · **Requirement IDs:** REQ-035, REQ-083 · **Labels:** backend · **Estimate:** S · **Sprint:** 2 (rank 310, ranked next; Tech Lead 2026-12-07)
**Risk:** risk:medium — The fix changes the agent system prompt, which every answer uses; no personal data, no auth, no infrastructure. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none. Coordinate with AIAD-343, which also changes `SYSTEM_PROMPT`: whichever PR merges second merges `origin/development` and keeps both changes.
**Branch:** `fix/AIAD-346-answer-language` off `development`

## Goal
The agent answers in the language of the user's question: an English question gets an English answer, a German question a German answer (REQ-035 acceptance criterion "answers in the language of the question"; REQ-083 "The AI replies in the user's language").

## Context
- Evidence (IT Operations, 2026-12-07, relayed by the Orchestrator): in the Dev eval runs of the synthetic tenant `eval`, all three answers that IT Operations looked at were in Dutch or German, although the questions were in English. Model: `gpt-5.4-2026-03-05`.
- The answers are in `app.eval_run.answer_text` (synthetic set). Ask the Orchestrator for them; do not connect to the Dev database yourself.
- The rule today: rule 1 of `SYSTEM_PROMPT` in `backend/src/aiad/agent/prompts.py` ("Answer in the language of the user's question."). `backend/tests/agent/test_graph.py` checks that text.
- AIAD has no locale or language setting per tenant or user (no `locale` or `language` field in `backend/src/aiad` or the migrations). So "the eval tenant's locale" is not a setting to check; check the inputs that reach the model instead:
  - the system prompt and its rule order;
  - the eval questions (`eval/cases/*.yaml`; the `-de` cases are German, the `-en` cases English);
  - the tool results in `<data>` blocks (synthetic data, `backend/src/aiad/synthetic/generator.py`) and the fixed tool messages (`agent/graph.py`, `agent/tools/*.py`);
  - the provider settings in `backend/src/aiad/ai_provider/` (for example a default language or region parameter).
- Reproduce locally with the Dev model if you can: `cd backend && uv run aiad eval --set synthetic` against a local database with `uv run aiad seed-synthetic --tenant eval`, and read the answers in `app.eval_run`. Run it several times; answers vary.

## Constraints
- Find the root cause first and write it in the PR with the evidence (which inputs, how many runs, which languages).
- Keep the language rule general (the user's language), not "always English": REQ-083 says the AI replies in the user's language.
- Do not weaken any other rule of the system prompt.
- Synthetic data only. No secret, no `.env` value in the PR or the logs.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- The failing injection cases: AIAD-343.
- A language setting per user or tenant.
- Anything else; note it as a comment on the item.

## Done when
- [ ] The PR states the root cause with the evidence.
- [ ] A check in the eval set catches an answer in the wrong language: for example a rubric line "The answer is in English." on some `-en` cases and "Die Antwort ist auf Deutsch." on some `-de` cases, or an equivalent grading rule with a test in `backend/tests/eval/` (REQ-035).
- [ ] A test in `backend/tests/agent/` pins the language rule of the system prompt (REQ-035, REQ-083).
- [ ] Locally, 3 runs of `uv run aiad eval --set synthetic` give only answers in the language of the question. The PR shows the scores (no answer text of real data; synthetic answers may be quoted).
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent tests/eval && uv run aiad eval --set synthetic --cases 10`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-346 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
