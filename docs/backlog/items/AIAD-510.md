---
key: AIAD-510
type: task
title: "Documents for Asana and the sign-in connections: connectors page, user
  guide, runbook and traceability"
status: done
parent: AIAD-488
labels:
  - docs
  - risk:low
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/440
---
## Goal
The technical documents, the user guide and the runbook describe Asana and the sign-in connections as built. Each build task updates its own part; this task closes the rest.

Brief: [docs/tasks/AIAD-510.md](../../tasks/AIAD-510.md) · Requirements: REQ-065, REQ-097, REQ-098, REQ-099, REQ-100 · Risk: risk:low · Estimate: S · Branch: `docs/AIAD-510-asana-and-sign-in-documents` · Approx. lines: 300

## Areas likely touched
- `docs/technical/connectors.md`, `docs/technical/data-model.md`, `docs/user-guide.md`, `docs/runbook.md`, `docs/runbook/`, `docs/architecture.md`, `docs/traceability.md`.

## Acceptance checks
- Each document above describes Asana and the sign-in connections as built, with synthetic examples only (REQ-065).
- No document says "planned" or "not built" for a part that is on `development`.
- `node scripts/trace.mjs --phase 4` shows no gap for REQ-097 to REQ-100.
- End-to-end check: `node scripts/trace.mjs --phase 4`

## Dependencies
- AIAD-469
- AIAD-498
- AIAD-500
- AIAD-503
- AIAD-505
- AIAD-507
- AIAD-508
- AIAD-509

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): Review of PR 429, for the next update of ADR-009 by the Tech Lead (a Tech Lead merge path). Finding 2: say that a correction of a scope marked (C) before its provider is enabled goes into the table update and needs no new amendment. Finding 5: the sentence on the same client secret in all environments applies only when one app serves all environments (item 2 also allows one app for each environment). Also open: a dated note for Asana in docs/prd.md (Tech Lead).
- 2026-12-17 (orchestrator): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): in_review -> done
