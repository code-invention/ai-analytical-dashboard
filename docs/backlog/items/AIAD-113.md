---
key: AIAD-113
type: task
title: "Walking skeleton: browser → web → api → db on Dev, with nginx proxy
  rules and security headers"
status: done
parent: AIAD-74
labels:
  - devops
  - risk:high
  - sprint-1
estimate: M
rank: 1100
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/40
---
## Goal
One end-to-end path works on Dev: the SPA loads from `web`, calls `/health` and a `GET /api/ping` that runs `SELECT 1` without a tenant context and reads no tenant data, and the page shows the result; `web` proxies `/api/*` and `/health`, passes SSE through and sets the security headers.

Brief: [docs/tasks/AIAD-113.md](../../tasks/AIAD-113.md) · Requirements: REQ-062, REQ-068, REQ-035 · Sprint: 1 · Branch: `feat/AIAD-113-walking-skeleton-dev`

## Areas likely touched
- `frontend/nginx.conf` (proxy `/api/` and `/health` to `api:8000`; `proxy_buffering off` and `X-Accel-Buffering: no` for `text/event-stream`; 300 s read timeout; 25 MB body)
- Security headers: CSP without `unsafe-inline` scripts, HSTS, `X-Content-Type-Options`, `frame-ancestors 'none'`, `Referrer-Policy`
- `backend/src/aiad/main.py` (`GET /api/ping`, removed again when the auth task lands)
- `frontend/e2e/skeleton.spec.ts`

## Acceptance checks
- Given the Dev URL from the office network, when the page loads, then it shows "db ok".
- Given any response from `web`, when headers are checked, then the security headers are present.
- Given `GET /api/ping`, when it runs, then the response is exactly `{"db":"ok"}` and the handler runs `SELECT 1` and reads no table (unit test).
- Given the deploy-dev run of this PR, when it ends, then the JSON summary shows `"health":"ok"`.

## Dependencies
- AIAD-111
- AIAD-112
- AIAD-114

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-11-16: backlog -> in_progress
- 2026-11-16: in_progress -> in_review
- 2026-11-16: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/40. Follow-up from the PR #40 review: a CI job that starts Compose and runs skeleton.spec.ts (workflow change); the item is created after PR #41 merges, to avoid a key clash.
- 2026-11-16: Follow-up from the PR #40 review: AIAD-242 (CI job that runs skeleton.spec.ts against a Compose stack).
- 2026-11-16: PR #40 merged at 33fea64. Dev deploy run 43894836977: pull, migrate, up and health ok, status ok. Tech Lead saw 'db ok' on the Dev URL from the office network (2026-11-16).
- 2026-11-16: in_review -> done
