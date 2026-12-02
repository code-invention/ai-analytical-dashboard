---
key: AIAD-157
type: task
title: Suggest client and project links across sources and add confirm and reject APIs
status: done
parent: AIAD-29
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: M
rank: 2070
---
## Goal
A worker job proposes links between MOCO, Jira, TeamOS and HubSpot clients and projects (trigram + embedding, small model for the reason text) into `core.link_suggestion` with confidence and reason; `GET /api/admin/link-suggestions`, `POST …/{id}/confirm|reject`; confirmed links go to `core.source_ref` (many-to-many); rejected pairs are never suggested again; queries use confirmed links only.

Brief: [docs/tasks/AIAD-157.md](../../tasks/AIAD-157.md) · Requirements: REQ-017 · Sprint: 2 · Branch: `feat/AIAD-157-client-project-link-suggestions`

## Areas likely touched
- `backend/src/aiad/model/link_suggestions.py`, `backend/src/aiad/admin/links.py`
- `backend/tests/admin/test_links.py`

## Acceptance checks
- Given unlinked records, when the job runs, then suggestions with reason and confidence exist (REQ-017).
- Given a rejected suggestion, when the job runs again, then the pair is not suggested.
- Given an unconfirmed suggestion, when a query uses the client, then only confirmed links count.

## Dependencies
- AIAD-276
- AIAD-274
- AIAD-133
- AIAD-134
- AIAD-136
- AIAD-144
- AIAD-266

## Log
- 2026-11-10 (planner): created
- 2026-11-19 (backend-engineer): From AIAD-118 review: core.link_suggestion has the standard policy, so only Management reads it. The mapping screen (REQ-017, architecture 3.2) needs Admin to read and confirm suggestions. Add an Admin-readable path (curated view or policy) in this task.
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-157.md.
- 2026-12-01 (orchestrator): added dependency AIAD-274 (follow-up from the AIAD-270 reviews)
- 2026-12-01 (planner): added dependency AIAD-276 (follow-up from the AIAD-270 reviews)
- 2026-12-02: backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_progress
- 2026-12-02: in_progress -> in_review
- 2026-12-02: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/158
- 2026-12-02 (orchestrator): in_review -> done
