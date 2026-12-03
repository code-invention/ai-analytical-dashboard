---
key: AIAD-165
type: task
title: Add search_knowledge and resolve_entity tools with data blocks
status: done
parent: AIAD-50
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: M
rank: 2150
---
## Goal
`search_knowledge` wraps the hybrid search; `resolve_entity(name)` maps a name to an AIAD client or project by trigram + embedding and returns candidates when ambiguous so the agent asks back; tool results enter the model only as `<data source=… id=…>` blocks.

Brief: [docs/tasks/AIAD-165.md](../../tasks/AIAD-165.md) · Requirements: REQ-038, REQ-022, REQ-069 · Sprint: 2 · Branch: `feat/AIAD-165-tools-search-resolve`

## Areas likely touched
- `backend/src/aiad/agent/tools/search_knowledge.py`, `agent/tools/resolve_entity.py`, `agent/data_blocks.py`
- `backend/tests/agent/tools/test_knowledge_tools.py`

## Acceptance checks
- Given "Acme", when resolved, then the matching client returns (REQ-038).
- Given a name with two matches, when resolved, then both candidates return and the answer asks which one.
- Given a search result, when it reaches the model, then it is inside a data block with provenance.

## Dependencies
- AIAD-161
- AIAD-158
- AIAD-157

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (orchestrator): Tech Lead decision 2026-12-02, option (a): add migration 0031 (curated.v_entity_name view with grants to aiad_app and aiad_ai, down_revision 0030) in this task; trigram-only matching replaces trigram + embedding because no name embeddings exist. Resume after PR #180 merges (one migration head in flight).
- 2026-12-03 (orchestrator): ready -> done
