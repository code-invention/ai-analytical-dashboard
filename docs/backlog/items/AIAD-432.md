---
key: AIAD-432
type: task
title: "External: run a full TeamOS backfill on Dev after AIAD-397, AIAD-398 and
  AIAD-399 are merged"
status: backlog
parent: AIAD-17
labels:
  - devops
  - risk:high
  - sprint-3
  - external
estimate: S
rank: 2929
---
## Goal
On Dev, every existing TeamOS project row has the fields that AIAD-397, AIAD-398 and AIAD-399 add: `start_date`, `links`, the text sections (overview, success criteria, business value) and the Team rows. An incremental sync fills them only for pages that change, so a full backfill is needed once.

This is work for people (IT Operations or the Tech Lead on Dev), not for an agent.

Requirements: REQ-005, REQ-030, REQ-077 · Risk: risk:high (a full sync of real data on Dev; the Team rows hold the names of people, REQ-077; no schema change) · Estimate: S · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it) · Owner: IT Operations or Tech Lead (external) · Branch: none (no PR)

Source: PR #307 review, rounds 2 and 4 (`Tech Lead check:` "Dev needs a full TeamOS sync or backfill to fill `start_date` and `links` on existing rows"); main-session finding 13.

## Areas likely touched
- Dev environment only (no repository change).

## Acceptance checks
- Given the three PRs (#307, #311, #312) are merged and deployed to Dev, when an Admin queues a TeamOS backfill (`POST /api/admin/connectors/teamos/sync` with `{"kind": "backfill"}`; it runs after the end of business hours, 18:00 Europe/Berlin; `startNow` applies to a first import only and answers 409 here), then the run ends with status `success` (REQ-005).
- Given the run is done, when the Tech Lead opens Client 360 for a client with TeamOS projects, then the Projects section shows the start date, the links, the sections and the Team table where the TeamOS page has them (REQ-030). Record "checked" on this item, with no names or values (REQ-077).
- No personal OneDrive link is stored: `SELECT count(*) FROM core.project WHERE links::text ILIKE '%-my.sharepoint.com%'` gives 0 (REQ-077).

## Dependencies
- AIAD-397
- AIAD-398
- AIAD-399
- AIAD-427 (the Team table format is confirmed first)

## Log
- 2026-12-09 (planner): created
