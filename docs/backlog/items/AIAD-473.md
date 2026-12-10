---
key: AIAD-473
type: task
title: Fetch the single changed record for a verified webhook
status: backlog
parent: AIAD-26
labels:
  - backend
  - risk:high
estimate: M
---
## Goal
A verified webhook fetches only the record that it names, from the source API, and writes it through the normal raw and core path. Today (AIAD-200 branch, `backend/src/aiad/sync/webhook_fetch.py`) the job `webhook.fetch` queues an incremental sync of the whole source under the scheduler's dedupe key. That is correct but slower and uses more API calls per change. A per-record fetch needs a new connector method per source (for example `fetch_record(entity, record_id)` in the connector contract, `backend/src/aiad/sync/contract.py`), first for Jira and HubSpot.

Follow-up of AIAD-200. No sprint label: the Tech Lead plans it. REQ-014 is met in the running system by the incremental sync; this task makes it faster.

Requirements: REQ-014, REQ-015, REQ-001 · Risk: risk:high (it writes source data of a tenant from an external trigger; personal data in the records) · Estimate: M (one source per PR if it grows past 400 lines)

## Areas likely touched
- `backend/src/aiad/sync/contract.py` (new optional method)
- the Jira and HubSpot connectors (`fetch_record`)
- `backend/src/aiad/sync/webhook_fetch.py` (call the method; fall back to the incremental sync for a source without it)
- `backend/tests/sync/` (tests with synthetic fixtures)

## Acceptance checks
- Given a verified webhook for one Jira issue, when the job runs, then AIAD reads only that issue from the source and stores its current state (REQ-014).
- Given a source without `fetch_record`, when the job runs, then it queues the incremental sync as today (REQ-014).
- Given the record is not found at the source (deleted or no access), when the job runs, then AIAD stores no payload data and the next incremental sync or reconcile handles it (REQ-015).
- Given the webhook payload, when the job runs, then it uses only source, entity and record ID; it never stores a payload value (REQ-014).
- Given two tenants, when the job runs for tenant A, then it writes only rows of tenant A (REQ-066).

## Dependencies
- AIAD-200

## Log
- 2026-12-10 (planner): created (follow-up of AIAD-200)
