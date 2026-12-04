# AIAD-327: External: enable the MOCO and TeamOS connectors on Dev, run the first backfills, confirm links and check real data

**Story:** AIAD-15 · **Requirement IDs:** REQ-003, REQ-005, REQ-007, REQ-021, REQ-029, REQ-030, REQ-078, REQ-086 · **Labels:** devops, external · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — Real personal and client data on Dev, and environment configuration. Only the Tech Lead (or IT Operations for VM steps) does it. Agents never see the real data: they read only the counts of the AIAD-315 deploy summary.
**Depends on:** AIAD-315, AIAD-316
**Branch:** none (external work, no PR)
**ADRs:** ADR-008 (real data outside production), ADR-011 (environments and deploy flow)
**Origin:** Tech Lead request 2026-12-04: the pages look like wireframes; build them from the design boards and make Dev show real data, ahead of the remaining Sprint 2 feature tasks (`docs/plan.md` §13).

## Goal
Dev shows real Code Invention data: the MOCO (users, absences, time entries) and TeamOS connectors are enabled, their first backfills succeeded, incremental polls run, the curated aggregates and the knowledge index are filled, and the Tech Lead has checked the Management Overview, Client 360 and two chat questions with real numbers and pages.

## Context
- Owner: the Tech Lead (browser on Dev over VPN, Admin role) and IT Operations for the VM commands. Agents do not run these steps (Dev is VPN-only, and agents do not see real data, REQ-078).
- State on 2026-12-04 (main session and planner, checked against the code):
  - Credentials: the Tech Lead stored the MOCO key (with the tenant's MOCO baseUrl) and the Notion integration token on Dev on 2026-12-01 (`hasCredentials: true`). No new credential task is needed unless the AIAD-315 summary shows `hasCredentials: false`.
  - `PUT /api/admin/connectors/{source}` now exists (`enabled` and config keys). Gap (1) of 2026-12-01 is closed.
  - The test endpoint `POST /api/admin/connectors/{source}/test` now has the connector factories (`app.state.connector_factories` in `backend/src/aiad/main.py`). Gap (4) is closed.
  - TeamOS needs only the projects database ID after AIAD-316 (no clients database exists). Gap (2) is closed by AIAD-316.
  - TeamOS has no sensitive pages: no excluded pages are needed (gap 3).
  - MOCO areas: with no config row, the default is on for users, absences and time entries only (`DEFAULT_ON` in `backend/src/aiad/connectors/moco/areas.py`). `aiad moco-areas set` is needed only if `aiad moco-areas show <tenant>` differs (gap 5).
  - Nothing enqueues a first backfill automatically: the Admin queues it, and it waits for `BACKFILL_QUIET_HOURS`. Incremental polls start only after a successful backfill.
  - Jira: Code Invention has no Jira token, and it will not get one (Tech Lead, 2026-12-04). The Jira connector stays off for this tenant. The UI hides the Jira-based widgets and sections (Delivery health) when the Jira connector is not enabled (AIAD-318, AIAD-325). The check in step 9 does not expect Delivery health.
  - HubSpot: no access on Dev yet (AIAD-102). Without it, the HubSpot connector stays off for this tenant. The UI hides the HubSpot-based widgets and parts (Deals) when the HubSpot connector is not enabled, the same rule as for Jira (AIAD-318, AIAD-325; Tech Lead decision 2026-12-04, relayed by the Orchestrator; `docs/plan.md` §13). The check in step 9 does not expect Deals.
- The API source name of TeamOS is `teamos` (`API_TO_INTERNAL` in `backend/src/aiad/admin/connectors.py`); `notion` answers 404. The CLI steps run in the one-off `migrate` container: in `deploy/compose.yaml`, only `migrate` and `db` get the owner database password, and `api` does not. The `data-status` step in `deploy/deploy.sh` uses the same pattern (AIAD-315).
- Progress 2026-12-04: steps 1, 2 and 4 are done (PUT and test 200, both backfills queued 202). Next: step 5 after the first backfill.
- Steps (Tech Lead, browser console on https://aiad-dev.code-invention.com as Admin of the Code Invention tenant; the CSRF header as in the 2026-12-01 credential step):
  1. After AIAD-316 is deployed: `PUT /api/admin/connectors/teamos` with `{"enabled": true, "projectsDatabaseId": "<TeamOS projects database ID>"}`; then `POST /api/admin/connectors/teamos/test`.
  2. `PUT /api/admin/connectors/moco` with `{"enabled": true}`; then `POST /api/admin/connectors/moco/test`.
  3. IT Operations (optional check): `docker compose run --rm -T migrate aiad moco-areas show <tenant>` shows only users, absences, time entries on.
  4. `POST /api/admin/connectors/moco/sync` and `POST /api/admin/connectors/teamos/sync` with `{"kind": "backfill"}`. They run after the quiet-hours start.
  5. Next day: the Orchestrator reads the AIAD-315 `data` block of the latest Dev deploy (or triggers a no-change redeploy) and comments the per-connector status on this item.
  6. Links for Client 360: `GET /api/admin/link-suggestions` lists the link suggestions; confirm the right ones with `POST /api/admin/link-suggestions/{id}/confirm` (`backend/src/aiad/admin/links.py`) (TeamOS client ↔ MOCO time-entry project, REQ-017). Without confirmed links, Client 360 shows "no linked record" for MOCO.
  7. IT Operations: `docker compose run --rm -T migrate aiad seed-dashboards <tenant>` (after AIAD-325 for the new layout).
  8. Removed (Tech Lead, 2026-12-04): no Jira credential step. Code Invention has no Jira token. HubSpot follows only when access exists (AIAD-102).
  9. Check (Tech Lead, not agents): the Management Overview shows non-zero Hours and Billable ratio; Client 360 of one TeamOS client shows its TeamOS summary and, with a confirmed link, hours; the chat answers "How many hours did we book last month?" with a number and its Sources, and "What does the TeamOS playbook say about <topic>?" with a cited TeamOS page.
- If a step fails, the Tech Lead tells the Orchestrator the step and the HTTP status (no response body with real data). The Orchestrator asks the planner for a fix task.
- Requirement text and acceptance criteria: `docs/requirements.md` (`### REQ-003`, `### REQ-005`, `### REQ-007`, `### REQ-021`, `### REQ-029`, `### REQ-030`, `### REQ-078`, `### REQ-086`).

## Constraints
- No real data in tickets, logs, PRs or prompts (REQ-078): comments on this item name steps, states and counts only.
- Never production.

## Out of scope
- Synthetic demo data and a synthetic demo tenant. The Tech Lead decided (2026-12-04): no demo tenant and no task for it (`docs/plan.md` §13).
- Jira credentials and the Jira connector (no Jira token for Code Invention).
- Code changes (AIAD-315, AIAD-316).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the AIAD-315 deploy summary for Dev, when the Orchestrator reads it, then `moco` and `notion` each have a `backfill` run with status `success` and at least one `incremental` run with `success`, and `core` and `curated` counts are non-zero (REQ-003, REQ-005, REQ-007).
- [ ] Given the knowledge index, when the summary shows the chunk count, then it is non-zero for TeamOS (REQ-021).
- [ ] Given the Tech Lead's check (step 9), when they open the pages and ask the two questions, then each shows real, non-empty numbers or a cited page; the Tech Lead records "checked" (no values) on this item (REQ-029, REQ-030).
- [ ] Given the HubSpot connector is not enabled for the tenant, when the Tech Lead opens the Management Overview and Client 360 in step 9, then the pages show no Deals widget or part and no "No data yet" for Deals (REQ-029, REQ-030).
- [ ] Step 7 is not a close condition. If AIAD-325 has not merged when the other steps are done, the item closes, and the Orchestrator adds a comment on AIAD-325: "After the merge, IT Operations runs `aiad seed-dashboards <tenant>` on Dev". If AIAD-325 has merged, step 7 is done before the item closes.
- [ ] End-to-end check: the `data` block of the latest `deploy-dev.yml` run summary (`gh run view <id> --log | grep '"data"'`).
- [ ] Item AIAD-327 moved through `in_progress` → `done` with `node scripts/backlog.mjs`.
