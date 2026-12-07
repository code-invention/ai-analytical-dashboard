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
- 2026-12-07 (planner): Step 4/6, TeamOS finding (main session, Dev, 2026-12-07): projectsDatabaseId was set on 2026-12-04 to <ID of the 'Projects' page>, the 'Projects' PAGE, not the inline 'List' database with the 12 projects and the Client column. Dev showed core.project = 38, core.client = 0, unlinked-records []. The Tech Lead set the inline database <ID of the inline 'List' database>; test ok:true; TeamOS backfill queued (after 18:00 Berlin). PUT also accepted the placeholder '<the 32 characters>' with 200. Planner answers from the code: (2) Why the page ID passed: test_connection only calls GET /v1/users/me (connectors/teamos/connector.py:62-63, via admin/connectors.py:204), so it checks the token, not the config; ConfigBody checks only max_length=64 (admin/connectors.py:281) and parse_config only the type (sync/connector_config.py:37). The backfill lists every shared page through Notion search (connector.py:141) and stores each as a document (connector.py:187); a page becomes a project only when parent.database_id equals the configured ID (connector.py:179). A page ID never matches, so the wrong ID can produce NO TeamOS project and NO TeamOS client. The 38 core.project rows are most likely Jira projects: jira/core_mapping.py:163-165 writes one core.project per Jira project key of the synced issues (source jira). Check: SELECT source, count(*) FROM core.project GROUP BY source (tenant of Dev). If any row has source notion, the 'Projects' object is a database, not a page. (1) Cleanup: no task is needed. The PUT of the new ID queued a reconcile at once (admin/connectors.py:334, 354-362); the 02:00 reconcile repeats it (sync/scheduler.py:65). The reconcile lists every TeamOS entity key, also when empty (connector.py:73), and hard-deletes (not soft-deletes) every notion client/project/document raw row that the new listing does not return, with its core rows and dependents (sync/reconcile.py, _purge and delete_core_rows). So notion project rows of the old ID, if any, go at the first reconcile after the change; Jira project rows stay (they are correct). There is no mass-delete guard: a wrong or empty database ID would make that reconcile delete every TeamOS project row and its links (core.source_ref, core.link_suggestion). A manual reconcile: POST /api/admin/connectors/teamos/sync with kind reconcile. Follow-up: AIAD-349 (config validation: PUT 422 for a value that is not a Notion ID; test rejects a page ID).
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: on Dev the Tech Lead created the TeamOS registry clients through the admin API: 9 created. One look-alike pair is being merged: the extra client is deleted, and the spelling is fixed in TeamOS. The anonymised case is the acceptance example of AIAD-375 and AIAD-376 (REQ-093).
