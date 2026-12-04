---
key: AIAD-327
type: task
title: "External: enable the MOCO and TeamOS connectors on Dev, run the first
  backfills, confirm links and check real data"
status: ready
parent: AIAD-15
labels:
  - devops
  - risk:high
  - sprint-2
  - external
estimate: S
rank: 2133
---
## Goal
Dev shows real Code Invention data: the MOCO (users, absences, time entries) and TeamOS connectors are enabled, their first backfills succeeded, incremental polls run, the curated aggregates and the knowledge index are filled, and the Tech Lead has checked the Management Overview, Client 360 and two chat questions with real numbers and pages.

Brief: [docs/tasks/AIAD-327.md](../../tasks/AIAD-327.md) · Requirements: REQ-003, REQ-005, REQ-007, REQ-021, REQ-029, REQ-030, REQ-078, REQ-086 · Sprint: 2 · Branch: none (external work, no PR)

## Areas likely touched
- Dev environment only (no repository change).

## Acceptance checks
- Given the AIAD-315 deploy summary for Dev, when the Orchestrator reads it, then `moco` and `notion` each have a `backfill` run with status `success` and at least one `incremental` run with `success`, and `core` and `curated` counts are non-zero (REQ-003, REQ-005, REQ-007).
- Given the knowledge index, when the summary shows the chunk count, then it is non-zero for TeamOS (REQ-021).
- Given the Tech Lead's check (step 9), when they open the pages and ask the two questions, then each shows real, non-empty numbers or a cited page; the Tech Lead records "checked" (no values) on this item (REQ-029, REQ-030).

## Dependencies
- AIAD-315
- AIAD-316

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): brief updated: no Jira token for Code Invention, step 8 removed; no demo tenant (Tech Lead, docs/plan.md §13)
