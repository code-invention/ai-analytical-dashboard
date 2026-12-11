---
key: AIAD-221
type: task
title: "Write the technical documentation: architecture update, data model,
  connectors and index"
status: done
parent: AIAD-77
labels:
  - docs
  - risk:low
  - sprint-3
estimate: M
rank: 3310
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/409
---
## Goal
The handover pack has current technical docs: `docs/architecture.md` matches the built system (including the PII inventory), plus data model, connector and index pages and the list of every hosting, backup and AI endpoint with its region.

Brief: [docs/tasks/AIAD-221.md](../../tasks/AIAD-221.md) · Requirements: REQ-065, REQ-077, REQ-079 · Sprint: 3 · Branch: `docs/AIAD-221-technical-documentation`

## Areas likely touched
- `docs/architecture.md`, `docs/technical/data-model.md`, `docs/technical/connectors.md`, `docs/technical/knowledge-index.md`, `docs/api/openapi.yaml`

## Acceptance checks
- Given the docs, when a reviewer compares them with the code, then no listed component, table or env var is missing (REQ-065).
- Given the endpoint list, when reviewed, then each hosting and backup endpoint is in the EU (REQ-079).

## Dependencies
- AIAD-154
- AIAD-158

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-10: ready -> in_progress
- 2026-12-10 (orchestrator): in_progress -> in_review
- 2026-12-10 (orchestrator): Orchestrator decisions: one PR at ~580 lines (handover pack, no split); 28 pre-existing OpenAPI struct errors and the duplicate key fixed in scope (Done-when: redocly lint passes). Merges after #408 (211) and 227; development is merged in and the docs rechecked before the close.
- 2026-12-10 (orchestrator): Tech Lead decision 2026-12-10 (PR #409 review finding 7, REQ-079): merge the docs and close AIAD-221 when the review passes; the REQ-079 Done-when gap moves to the external item AIAD-479 (IT Ops endpoints + Tech Lead decision on GitHub, ghcr.io, Entra ID) before Gate 4.
- 2026-12-11 (orchestrator): Close (#409): review 4 APPROVE on 5c8472ac; REQ-079 gap tracked in AIAD-479 (Tech Lead decision 2026-12-10). Follow-ups (nits): architecture.md:861 Not-EU sentence should cover only the hosting, backup and AI tables; connectors.md names the request recorder test (backend/tests/sync/recorder.py); app.excluded_page.title missing in the PII inventory; core.client.name personal in section 9 but reviewed_not_personal in pii_columns.yaml.
- 2026-12-11 (orchestrator): in_review -> done
