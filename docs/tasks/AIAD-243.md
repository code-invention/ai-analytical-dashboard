# AIAD-243: Set X-Request-ID from nginx on the API locations

**Story:** AIAD-82 · **Requirement IDs:** REQ-070 · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Production web config: `frontend/nginx.conf` ships in the `web` image that runs on Production. Only the Tech Lead merges the PR (ADR-014).
**Depends on:** AIAD-121, AIAD-242 (adds `deploy/compose.e2e.yaml`, the CI job that runs `skeleton.spec.ts`, and the burst test)
**Branch:** `fix/AIAD-243-nginx-request-id` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
The `web` container sets the request ID. On every location that proxies to `api`, nginx replaces any client `X-Request-ID` header with its own `$request_id`. The API then logs an ID that the client cannot choose. Follow-up of AIAD-121 (REQ-070).

## Context
- Files to change or add:
  - `frontend/nginx.conf`: add `proxy_set_header X-Request-ID $request_id;` to each `location` that has `proxy_pass $api`. Today these are `location /api/`, `location = /health` and `location = /api/ping` (AIAD-122 removes `/api/ping`; if it is gone, skip it).
  - `frontend/e2e/skeleton.spec.ts`: add the request ID tests (see Done when). Put them before the rate-limit burst test from AIAD-242.
- Why each location: every proxy location already calls `proxy_set_header`, so a `proxy_set_header` at server level is not inherited. Put the line in each location.
- Interfaces to respect:
  - `backend/src/aiad/logging.py`, `RequestIdMiddleware`: it reads `X-Request-ID`, accepts it only if it matches `[A-Za-z0-9._-]{1,64}`, otherwise makes a new ID, binds it to the logs and echoes it in the response header `X-Request-ID`. nginx `$request_id` is 32 hex characters, so the API accepts it. Do not change the middleware.
  - The security headers are set only at server level. Do not add `add_header` to a location: it drops every inherited header (see the comment at the top of `nginx.conf`).
- Requirement text: `docs/requirements.md` (`### REQ-070`). Design: `docs/architecture.md` §10 ("one correlation ID per request, `X-Request-ID` from `web`").
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Change only the request ID header. Keep every other proxy setting, the rate limit and the headers as they are.
- The skeleton tests need a running stack (`E2E_BASE_URL`). Use the CI-only override `deploy/compose.e2e.yaml` and the Compose E2E CI job from AIAD-242. Do not add another override.
- The request ID tests and the burst test share the `probe` rate-limit bucket (`/health` and `/api/ping`). Put the new tests before the burst test in `skeleton.spec.ts`, so that the burst test stays last and no request ID test gets a 429.
- Synthetic data only (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- `$request_id` in the nginx access log, and request IDs in the worker, jobs and audit entries (AIAD-244).
- The README note about the client request ID (AIAD-245 writes it).

## Done when
- [ ] Given a request to `/api/ping` (or another API location) with the header `X-Request-ID: client-chosen-id`, when it passes `web`, then the response header `X-Request-ID` is not `client-chosen-id` and matches `^[0-9a-f]{32}$` (the API echoes the value it received).
- [ ] Given a request to `/health` with the valid client header `X-Request-ID: 0123456789abcdef0123456789abcdef`, when it passes `web`, then the response header `X-Request-ID` matches `^[0-9a-f]{32}$` and is not `0123456789abcdef0123456789abcdef`. (Today the API accepts this value and echoes it, so the check fails before the change.)
- [ ] Given a request to `/health` without the header, then the response header `X-Request-ID` matches `^[0-9a-f]{32}$`. This is a regression check only: the API also makes a 32-hex ID when no header arrives.
- [ ] Given any response from `web`, then the existing security header tests in `skeleton.spec.ts` still pass.
- [ ] Tests: Playwright tests in `skeleton.spec.ts`, before the burst test; titles contain `[REQ-070]`, so `node scripts/trace.mjs` links them. The Compose E2E CI job from AIAD-242 runs them and skips none.
- [ ] End-to-end check: `docker network create edge; export IMAGE_TAG=local; C="docker compose -p aiad-e2e --env-file deploy/.env.example -f deploy/compose.yaml -f deploy/compose.e2e.yaml"; $C build web api && $C run --rm migrate && $C up -d --wait web api db && (cd frontend && E2E_BASE_URL=http://127.0.0.1:8080 npx playwright test e2e/skeleton.spec.ts --project=chromium --workers=1); $C down -v`
- [ ] Lint and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead merge on the code host (risk:high, ADR-014).
- [ ] Item AIAD-243 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
