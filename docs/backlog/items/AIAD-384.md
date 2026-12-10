---
key: AIAD-384
type: task
title: "Connect TeamOS with Notion OAuth: start, callback with state check and
  encrypted token storage"
status: done
parent: AIAD-361
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 2903
pr: "387"
---
## Goal
An Admin connects TeamOS by signing in to Notion. AIAD checks the `state`, exchanges the code on the server, stores the tokens encrypted for the tenant, and runs the access test.

Brief: [docs/tasks/AIAD-384.md](../../tasks/AIAD-384.md) · Requirements: REQ-096, REQ-002, REQ-067, REQ-068, REQ-070 · Risk: risk:high · Estimate: M · Sprint: 3 (rank 2903) · Branch: `feat/AIAD-384-notion-oauth-api` · Approx. lines: 390 · Tokens: ≈1.3M

## Areas likely touched
- See the brief.

## Acceptance checks
- Given a callback with a wrong or reused `state`, then nothing is saved and the browser is redirected to step 1 with `oauth=failed` (ADR-009 item 6 wins over the first brief text, which said 400) (REQ-096).
- Given a valid callback (fake Notion token endpoint), then the tokens are stored encrypted and the test runs (REQ-096).
- Given `error=access_denied`, then the redirect carries the stopped state and nothing is saved (REQ-096).
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_notion_oauth.py`

## Dependencies
- AIAD-379
- AIAD-380
- AIAD-370

## Log
- 2026-12-07 (planner): created
- 2026-12-09 (orchestrator): Tech Lead 2026-12-09: build and merge the code now with synthetic fixtures. The registration of the Notion integration and the secrets in each environment stay on the external item AIAD-380; the check with the real integration follows there.
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): Decisions (Orchestrator, standing instruction of the Tech Lead, 2026-12-09): build now with synthetic fixtures. The Notion token endpoint is a fake in the tests; no real call to Notion. Registration of the Notion integration and the secrets of each environment stay on AIAD-380. Where the brief or the ADR leaves a choice open, take the ADR amendment, else the simplest solution; each choice goes in the PR body under Decisions. Migration: 0052 (kind column, app.oauth_state, store_refreshed_token, purge_oauth_state).
- 2026-12-09 (orchestrator): in_progress -> in_review
- 2026-12-09 (orchestrator): Decision 2026-12-09 (Orchestrator under the standing instruction): a callback without a matching state row saves nothing and redirects to step 1 with oauth=failed, as ADR-009 item 6 says. The brief asked for 400; the ADR wins.
- 2026-12-10 (orchestrator): Bot review APPROVE on 78d649b9 (PR #387, review 3). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) an unknown or used state answers 303 to step 1 with oauth=failed and saves nothing (ADR-009 item 6) instead of the 400 of the brief; (2) accessKind and oauthAvailable added to the connectors overview in this PR; (3) the nginx callback location logs the path only; (4) deploy/compose.yaml passes the three NOTION_OAUTH settings to api and worker, empty by default; (5) one PR of about 1730 lines; (6) follow-ups AIAD-468 and AIAD-469 (backend, no sprint label) and AIAD-470 (external: env example names, Notion registration, ingress log check). Tech Lead check lines: deploy/compose.yaml, frontend/nginx.conf, the PR size, the ingress log of the callback query string (IT Operations, AIAD-470).
- 2026-12-10 (orchestrator): in_review -> done
