---
key: AIAD-511
type: task
title: "Specification: Asana as a data source and sign-in connections
  (requirements, ADR-009 amendment, design, tasks)"
status: done
parent: AIAD-363
labels:
  - docs
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/429
---
## Goal
The requirements, the decision record, the design and the tasks for Asana as a data source and for the sign-in connection of every source exist, so that the build can start after the Tech Lead merges this PR.

Brief: [docs/tasks/AIAD-511.md](../../tasks/AIAD-511.md) · Requirements: REQ-096, REQ-097, REQ-098, REQ-099, REQ-100 · Risk: risk:high · Estimate: M · Branch: `docs/AIAD-511-asana-oauth-specification` · Approx. lines: 2900

## Areas likely touched
- `docs/requirements.md`, `docs/open-questions.md`, `docs/architecture.md`, `docs/plan.md`, `docs/traceability.md`, `project/decisions/adr-009-app-secrets-on-the-vm.md`, `docs/backlog/items/`, `docs/tasks/`, `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.

## Acceptance checks
- `docs/requirements.md` has REQ-098, REQ-099 and REQ-100, REQ-097 without its deferral, and the change notes on REQ-088, REQ-089, REQ-091, REQ-095 and REQ-096.
- `project/decisions/adr-009-app-secrets-on-the-vm.md` has the Amendment 2026-12-17, status accepted, with the same wording as the Amendment 2026-12-07. The Tech Lead's merge records the decision.
- `docs/architecture.md` has §5.3 and §5.4, the API rows, the config keys, the PII rows, the setting names, the mapping rows and the endpoint rows.
- Each build task has an item and a brief with acceptance checks, dependencies, requirement IDs and a risk label.
- `node scripts/trace.mjs --phase 3` shows no gap, and `node scripts/backlog.mjs check` passes.
- End-to-end check: `node scripts/trace.mjs --phase 3 && node scripts/backlog.mjs check`

## Dependencies
- None.

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
