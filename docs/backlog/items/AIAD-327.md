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
- Given the HubSpot connector is not enabled for the tenant, when the Tech Lead opens the Management Overview and Client 360 in step 9, then the pages show no Deals widget or part and no "No data yet" for Deals (REQ-029, REQ-030).

## Dependencies
- AIAD-315
- AIAD-316

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): brief updated: no Jira token for Code Invention, step 8 removed; no demo tenant (Tech Lead, docs/plan.md §13)
- 2026-12-04 (orchestrator): Step 5, first read (Dev deploy 93e7bb5, 2026-12-04 13:51 UTC, first run of the new aiad-deploy script): deploy status ok; data and worker blocks set. Tenant code-invention: moco enabled, credentials yes, rawRecords 0, no runs yet; notion (TeamOS) enabled, credentials yes, rawRecords 0, reconcile success 12:59 UTC. Jobs: sync.reconcile done 1, sync.backfill queued 2. All core and curated table counts 0. Counts are pre-backfill (backfills run after the 18:00 quiet hours): step 5 needs another read after a later deploy. Worker: running, restartCount 0.
- 2026-12-04 (planner): brief updated: with HubSpot not enabled, the UI hides Deals; step 9 does not expect Deals (Tech Lead decision 2026-12-04, relayed by the Orchestrator; docs/plan.md §13)
- 2026-12-04 (orchestrator): Step 5, second read (Dev deploy a490554, 2026-12-04 15:53 UTC, run 47369037964): deploy status ok, health ok, eval ok. Tenant code-invention: moco enabled, credentials yes, rawRecords 0, no runs yet; notion (TeamOS) enabled, credentials yes, rawRecords 0, reconcile success 12:59 UTC. Jobs: sync.reconcile done 1, sync.backfill queued 2. All raw, core and curated table counts 0. Worker: running, restartCount 0. Still pre-backfill (the deploy ran before the 18:00 quiet-hours window): step 5 needs a read from a Dev deploy after the backfills ran.
- 2026-12-07 (orchestrator): Step 7 done (main session, 2026-12-07): IT Ops ran aiad seed-dashboards code-invention on Dev at image 55913dd (output: Management Overview shared with 2 users); the Tech Lead sees the Management Overview under Shared with me. Steps 6 (link suggestions) and 8 (Tech Lead check) are still open.
- 2026-12-07 (orchestrator): Step 6 update (main session, 2026-12-07): the link suggestions run against AIAD registry clients, and none exist on Dev yet (the Clients list reads source = aiad only). Step 6 now starts with creating registry clients from source records (POST /api/admin/registry/clients from /unlinked-records); the Tech Lead has the browser-console steps. The wrong empty-state copy is tracked in AIAD-348.
