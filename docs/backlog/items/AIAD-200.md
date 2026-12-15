---
key: AIAD-200
type: task
title: Receive verified Jira and HubSpot webhooks with replay protection and
  fetch the current record (Could)
status: done
parent: AIAD-26
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3100
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/414
---
## Goal
`POST /api/webhooks/{source}/{tenantKey}` verifies the source signature with the per-tenant secret (encrypted in the database), rejects replays, enqueues a high-lane fetch job keyed by source and record ID, and never trusts the payload; hourly polling stays as backup; `WEBHOOKS_ENABLED=false` in Dev.

Brief: [docs/tasks/AIAD-200.md](../../tasks/AIAD-200.md) · Requirements: REQ-014, REQ-015, REQ-075 · Sprint: 3 · Branch: `feat/AIAD-200-verified-webhooks-replay`

## Areas likely touched
- `backend/src/aiad/api/webhooks.py`, `backend/src/aiad/sync/webhook_verify.py`
- `backend/migrations/versions/<NNNN>_webhook_delivery.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message; `app.webhook_delivery`: tenant, source, delivery ID, received_at; unique)
- `backend/tests/api/test_webhooks.py`
- `deploy/README.md` (Staging `vhost.d` per-path allow, architecture §14 item 22)

## Acceptance checks
- Given a wrong or missing signature, when received, then 401 and no job (REQ-014).
- Given a valid request replayed after 6 minutes, when received, then it is rejected and no job is created.
- Given the same delivery ID twice within 5 minutes, when received, then one job exists and stored data equals one delivery.
- Given a lost webhook, when the next hourly poll runs, then the change is stored (REQ-015).
- Given Dev, when the path is called, then 404.

## Dependencies
- AIAD-128
- AIAD-134
- AIAD-153

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (planner): fixed migration number replaced with the next free revision; approval wording updated to the code-host merge checklist (ADR-014 as amended) (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (orchestrator): Tech Lead 2026-12-09: Code Invention does not use Jira or HubSpot; other tenants need HubSpot. Orchestrator decision under the Tech Lead's standing instruction of 2026-12-09: the item stays in sprint 3 because of the HubSpot part.
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-10 (orchestrator): Decision 2026-12-09 (Orchestrator under the standing instruction): (1) tenantKey = new column app.tenant.webhook_key (random 32 hex, unique, not secret). (2) Secret in its own table app.webhook_secret, sealed with the credential sealing (AAD tenant and 'webhook:<source>'), set only by the owner CLI 'aiad webhook-secret set' (stdin or --generate); no API route, so no secret can leave over HTTP. (3) Lookup by SECURITY DEFINER app.webhook_lookup for aiad_app; replay table app.webhook_delivery has INSERT only for aiad_app under RLS, purge function for aiad_worker in the daily retention job. (4) Replay ID = SHA-256 of the signed raw body (headers are unsigned). (5) Jira has no timestamp header: the signed body field 'timestamp' is the request time. (6) Verification failures: one fixed 401; oversize body 413; verified but no record ID: 200 and no job. (7) webhook.fetch job queues the existing incremental sync under the poll dedupe key; a single-record connector fetch is NOT built (follow-up). (8) HubSpot URI comes from AIAD_PUBLIC_URL, not Host.
- 2026-12-15 (backend-engineer): in_progress -> in_review
- 2026-12-15 (orchestrator): in_review -> done
- 2026-12-15 (orchestrator): Follow-ups from the PR #414 review (APPROVE on 94281945), all minor: tenant scope in webhook_fetch _RUNNING; stale webhook rows in docs/architecture.md section 12 and the openapi summary; unused WEBHOOK_SECRET_JIRA and WEBHOOK_SECRET_HUBSPOT in deploy/compose.yaml; getpass for the secret at a terminal; check HubSpot URI decoding; rate limit on the public route before Staging. Size about 1,390 lines, not split (one security unit).
