---
key: AIAD-191
type: task
title: "Build the client mapping screen: link suggestions, confirm and reject,
  and the registry client actions"
status: in_review
parent: AIAD-29
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 331
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/284
---
## Goal
An Admin sees the client link suggestions with reason and confidence, confirms or rejects them, links several records of one source to one client, and creates, renames or deletes AIAD clients.

Brief: [docs/tasks/AIAD-191.md](../../tasks/AIAD-191.md) · Requirements: REQ-017, REQ-076 · Risk: risk:low · Estimate: M · Sprint: 2 (rank 331) · Branch: `feat/AIAD-191-client-mapping-screen` · Approx. lines: 380 · Tokens: ≈1.3M

## Areas likely touched
- `backend/src/aiad/admin/links.py`
- `.../unlinked-records`
- `backend/src/aiad/admin/registry.py`
- `docs/tasks/AIAD-291.md`
- `docs/api/openapi.yaml`
- `frontend/src/routes/admin/mapping/clients.tsx`
- `frontend/src/features/mapping/`

## Acceptance checks
- Given a suggestion, when the Admin confirms it, then it leaves the list and shows as linked; a rejected one leaves the list (REQ-017).
- Given two records of one source, then the Admin can link both to one client (REQ-017).
- Given an unlinked record, then the Admin can create an AIAD client from it, rename it and delete it (REQ-017).
- End-to-end check: `cd frontend && npm test -- src/features/mapping`

## Dependencies
- AIAD-157
- AIAD-139
- AIAD-291

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-191.md.
- 2026-12-02 (planner): Must also include the 'create AIAD record' actions from AIAD-291: create an AIAD client or project by name, create one from an unlinked source record, rename and delete (endpoints /api/admin/registry/*, see docs/tasks/AIAD-291.md). Add AIAD-291 as a dependency.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: pulled into sprint 2 (rank 331, after the cut line at rank 328), at least the clients part. Planner split: clients here; projects AIAD-387 and people AIAD-388 in sprint 3.
- 2026-12-07 (planner): backlog -> ready
- 2026-12-08 (frontend-engineer): ready -> in_progress
- 2026-12-08 (frontend-engineer): in_progress -> in_review
