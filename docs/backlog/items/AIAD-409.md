---
key: AIAD-409
type: bug
title: Show access_rejected, not not_readable, when Notion rejects the TeamOS
  token for a pasted database link
status: done
parent: AIAD-356
labels:
  - backend
  - risk:low
  - sprint-2
estimate: S
rank: 320.6
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/300
---
Environment: dev; commit ea5d28f (AIAD-371 merged in PR #288)

## Steps to reproduce
1. Save a TeamOS access for a tenant. Then revoke the token in Notion (in a test: a fake Notion that answers 401).
2. As an Admin, call `POST /api/admin/connectors/teamos/resolve-link` with a link to a database.

## Expected / Actual
Expected: HTTP 422 with `failureClass: access_rejected` and a message that tells the Admin to connect TeamOS again with a new token.
Actual: `read_database` in `backend/src/aiad/connectors/teamos/connector.py` (about line 180) maps a 401 to `not_readable`, together with 400, 403 and 404. The message tells the Admin to share the database with the AIAD connection. That does not fix a revoked or wrong token. AIAD-403 added `SourceAccessRejected` for sync runs, but not for the link flow.

The API is on Dev now. The connect dialog step that shows this message comes with AIAD-374 (rank 323), so this fix merges before AIAD-374.

Fix direction:
- `DatabaseFailure` gets `access_rejected`. `read_database` returns it for a 401. A 400, 403 or 404 keeps its current class.
- `LINK_FAILURES` in `backend/src/aiad/admin/access_messages.py` gets the `access_rejected` message. `docs/api/openapi.yaml` lists the new class for the resolve-link 422.

Severity: major (the message tells the Admin to do the wrong thing)

Linked story: AIAD-356, requirements: REQ-091, REQ-090

Brief: [docs/tasks/AIAD-409.md](../../tasks/AIAD-409.md) · Risk: risk:low · Estimate: S · Sprint: 2 (rank 320.6) · Branch: `fix/AIAD-409-notion-link-access-rejected` · Approx. lines: 80 · Tokens: ≈0.5M

Source: PR #288 review (head 4d99b1a), finding 5.

## Dependencies
- None.

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): backlog -> ready
- 2026-12-08: ready -> in_progress
- 2026-12-08 (orchestrator): in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
