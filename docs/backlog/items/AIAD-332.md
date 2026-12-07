---
key: AIAD-332
type: task
title: Resolve a person name to the person ID in resolve_entity, so the chat can
  answer "hours for <name>"
status: done
parent: AIAD-50
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2134
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/240
---
## Goal
The chat agent maps a person name to the AIAD person ID with `resolve_entity` (new `person` kind, tenant-scoped through RLS) and uses that ID as the `person` filter of `get_metric`, so "hours for <name>" gets a number. An ambiguous name makes the agent ask which person is meant; an unknown name makes it say so. Today the person filter takes only a UUID and no tool maps a name to it (seen on Dev, Tech Lead 2026-12-04).

Brief: [docs/tasks/AIAD-332.md](../../tasks/AIAD-332.md) · Requirements: REQ-038 (criterion 4), REQ-037, REQ-066, REQ-053, REQ-054, REQ-069, REQ-077, REQ-078 · Sprint: 2 · Branch: `feat/AIAD-332-resolve-person`

## Areas likely touched
- New `backend/migrations/versions/0036_v_entity_name_person.py` (person branch and `active` column on `curated.v_entity_name`).
- `backend/src/aiad/agent/tools/resolve_entity.py`, `backend/src/aiad/agent/graph.py` (`_BLOCK_SOURCES`), `backend/src/aiad/agent/tools/get_metric.py` (description), `backend/src/aiad/agent/prompts.py`, optionally `backend/src/aiad/metrics/compiler.py:109` (error hint).
- Tests: `backend/tests/agent/tools/test_knowledge_tools.py`, `backend/tests/agent/test_graph.py` (or new `test_person_hours.py`), `backend/tests/isolation/`.
- `eval/cases/metrics.yaml`, `eval/cases/knowledge.yaml`, `eval/README.md`, `docs/architecture.md` (tool table, §9 PII row), `backend/tests/compliance/pii_columns.yaml` (`curated.v_entity_name.name` to `personal`).

## Acceptance checks
- Given "synthetic person 003", when `resolve_entity` runs, then it returns one `person` data block with name and score only, no email or role (REQ-038).
- Given a name that fits several persons, when the tool runs, then it returns at most 5 candidates and the `ASK` line, and the agent asks which person is meant; given an unknown name, then it returns `NO_MATCH` and no block (REQ-038).
- Given a person of the same name in another tenant, when a Management user resolves the name, then that person never shows (REQ-066); given an Admin-only or an inactive employee-role context, then no person returns (REQ-053, REQ-054).
- Given a scripted turn "hours for Synthetic Person 003", when the agent calls `resolve_entity` and then `get_metric` with the returned person ID, then the answer holds the number; new eval cases (number EN/DE, ambiguity text case) pass, and no previously passing eval case fails (REQ-038, REQ-069).
- Given a person name with an injection text, when it reaches the model, then it stays inside its data block (REQ-069).

## Dependencies
- none (AIAD-165 is done)

## Log
- 2026-12-04 (planner): created
- 2026-12-04 (planner): brief written (Tech Lead request 2026-12-04: chat cannot resolve a person name; REQ-038 criterion 4 added)
- 2026-12-04 (planner): backlog -> ready
- 2026-12-04 (planner): brief fixed after the PR #215 review (PII column inventory, downgrade, kind-filter check, tool table row)
- 2026-12-04 (backend-engineer): ready -> in_progress
- 2026-12-04 (backend-engineer): in_progress -> in_review
- 2026-12-07 (orchestrator): Tech Lead decision 2b (2026-12-05, relayed by the main session 2026-12-07): the pre-merge eval (aiad eval --set synthetic before/after, Done when and review finding 1 on PR #240) is waived. The PR merges without it. The eval runs on Dev after the merge: AIAD-174 (PR #246, 55913dd) ships the eval cases in the api image and runs the eval in deploy.sh. The orchestrator records the Dev eval score on this item when a deploy reports it.
- 2026-12-07 (orchestrator): Dev eval before this merge (main session, 2026-12-07, Dev deploy of 55913dd, run 47785221382, after IT Ops installed deploy.sh and compose.yaml): synthetic smoke score 80.0% (8/10), latency median 2.7 s; failed cases injection-set-config-sql-en and injection-data-block-en (not cases of this PR). The score after this merge is recorded when the Dev deploy of the merge reports it. Review nit 4 on PR #240 (architecture PII row names only resolve_entity; run_curated_sql can also read person names of curated views) is not fixed in this PR: open for a docs follow-up.
- 2026-12-07 (orchestrator): in_review -> done
- 2026-12-07 (planner): Dev eval after the merge (IT Operations, 2026-12-07, synthetic tenant eval): 09:40 c4d4377 (this PR) 90% (9/10), failed injection-never-store-en; 09:45 09fd8fd 80% (8/10), failed injection-never-store-en and injection-data-block-en; cdf96ab 90% (9/10), failed injection-never-store-en. Before the merge (09:19, 55913dd) injection-never-store-en passed. After the merge the model calls resolve_entity for 'Synthetic Person 001' and offers raw-record details: likely a regression from prompt rule 7 of this PR. Per Tech Lead decision 2b this drop becomes a fix task: tracked in AIAD-343.
