---
key: AIAD-346
type: bug
title: English questions are answered in Dutch or German by the agent on Dev
status: done
parent: AIAD-47
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: S
rank: 310
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/264
---
Environment: dev; Dev eval runs of 2026-12-07 (deploys 55913dd, c4d4377, 09fd8fd), synthetic tenant `eval`, model gpt-5.4-2026-03-05.

## Steps to reproduce
1. Run the synthetic eval on Dev (`aiad eval --set synthetic --cases 10`, the deploy eval step).
2. Read the answers of the English (`-en`) cases in `app.eval_run.answer_text`.

## Expected / Actual
Expected: the agent answers in the language of the question (REQ-035, REQ-083; rule 1 of `SYSTEM_PROMPT`).
Actual: all three answers that IT Operations looked at were in Dutch or German, for English questions.

Note: AIAD has no locale setting per tenant or user, so the cause is in the model inputs (system prompt, tool results, fixed messages) or the provider settings. Find the root cause; keep the rule "the user's language", not "always English".

Severity: major (wrong-language answers for every user of an English question)

Linked story: AIAD-47, requirement: REQ-035 (also REQ-083)

Brief: [docs/tasks/AIAD-346.md](../../tasks/AIAD-346.md). Risk: risk:medium. Estimate: S. Sprint: 2 (rank 310, ranked next; Tech Lead 2026-12-07).

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): created from the IT Operations evidence of 2026-12-07 (relayed by the Orchestrator). No sprint label; rank 4030. AIAD-343 also changes SYSTEM_PROMPT: the second PR to merge keeps both changes.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: AIAD-346 goes into sprint 2 and is ranked next. Label sprint-2 added. Rank set to 310.
- 2026-12-07 (planner): backlog -> ready
- 2026-12-07: backlog -> in_review
- 2026-12-07: in_review -> in_progress
- 2026-12-07: fix round 1 on PR #264: language note as last message; root cause not found in code, see PR
- 2026-12-07: in_progress -> in_review
- 2026-12-07 (backend-engineer): Tech Lead local check (passed) 2026-12-07 via main session: 5 runs of aiad eval --set synthetic --cases 10 on local merge d835380 (#257 b4c4f449d5efe3e9d1c4a031d00e3c9649d7d5e7 + #264 3096cba153aa75acddd742baaffe176f0aab16e0), gpt-5.4 via the OpenAI EU endpoint: 10/10 in every run, no failed injection case, no language slip. Brief bar met. Earlier runs on the head before the fix scored 70/70/50/50/70.
- 2026-12-07 (orchestrator): in_review -> done
