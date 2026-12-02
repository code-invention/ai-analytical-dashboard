---
key: AIAD-291
type: task
title: Create and maintain AIAD registry clients and projects through the
  mapping-screen API
status: done
parent: AIAD-29
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2075
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/180
---
## Goal
A tenant Admin creates, renames and deletes AIAD registry clients and projects (`core.client` / `core.project` rows with `source = 'aiad'`) through the mapping-screen API: by name, or from one unlinked source record with a confirmed `core.source_ref` link in the same transaction. No automatic seeding (no master system, PRD 4.3). The `link.suggest` job (AIAD-157) then suggests links against these records.

Brief: [docs/tasks/AIAD-291.md](../../tasks/AIAD-291.md) · Requirements: REQ-017 · Sprint: 2 · Branch: `feat/AIAD-291-aiad-registry-records`

## Areas likely touched
- `backend/migrations/versions/<NNNN>_aiad_registry_admin.py` (revision number decided at build time: next free after `origin/development`)
- `backend/src/aiad/admin/registry.py`, `backend/src/aiad/main.py`
- `backend/tests/admin/test_registry.py`, `docs/api/openapi.yaml`

## Acceptance checks
- Given an Admin, when they create an AIAD client by name, then a `source = 'aiad'` row exists and the list returns it (REQ-017).
- Given an unlinked source record, when the Admin creates a registry record from it, then the record and a confirmed `core.source_ref` link exist in one transaction.
- Given a registry record, when the Admin deletes it, then its `source_ref` and `link_suggestion` rows are gone.
- Given a non-Admin or another tenant, when they call the endpoints, then 403 or 404.

## Dependencies
- AIAD-157

## Log
- 2026-12-02 (planner): created from PR #158 review finding 1 (Tech Lead option a); decision in docs/architecture.md 3.1 "AIAD registry"
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (orchestrator): ready -> in_progress
- 2026-12-02 (orchestrator): in_progress -> in_review
- 2026-12-02 (orchestrator): Follow-up: advisory lock against concurrent link confirm and create-from-source (also in 0027), review #180 finding 3
- 2026-12-02 (orchestrator): Size exception accepted by the Orchestrator: about 870 lines, migration and router are one security unit (review #180 finding 5)
- 2026-12-02 (orchestrator): in_review -> done
