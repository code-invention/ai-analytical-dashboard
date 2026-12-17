---
key: AIAD-492
type: task
title: "Shared OAuth module: start and callback routes for every provider, with PKCE"
status: done
parent: AIAD-362
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/431
---
## Goal
`GET /api/admin/connectors/{source}/oauth/start` and `…/oauth/callback` serve each provider of the table. The TeamOS paths and their behaviour do not change. The request uses PKCE for a provider that documents it. The overview says `oauthAvailable` for each source.

Brief: [docs/tasks/AIAD-492.md](../../tasks/AIAD-492.md) · Requirements: REQ-097, REQ-099, REQ-096, REQ-068, REQ-070 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-492-oauth-routes-per-source` · Approx. lines: 390

## Areas likely touched
- `backend/src/aiad/admin/oauth.py` (new), `backend/src/aiad/admin/notion_oauth.py` (removed), `backend/src/aiad/main.py`, `backend/src/aiad/admin/connectors.py` (`oauthAvailable`), `backend/migrations/versions/` (new), `frontend/nginx.conf`, `docs/api/openapi.yaml`, `backend/tests/admin/`, `backend/tests/compliance/test_nginx_callback_log.py`.

## Acceptance checks
- Given the Notion tests of AIAD-384, when the suite runs, then they pass with no change in their expectations (REQ-096).
- Given an enabled provider with its three settings, when an Admin opens `start`, then the answer is a 302 to the authorize URL of the provider table with the client ID, the redirect URI of the setting, the scopes, the extra parameters and a `state`; for a provider with PKCE it also has `code_challenge` and `code_challenge_method=S256` (REQ-097, REQ-099).
- Given an unknown `{source}`, a provider that is not enabled or a source without its three settings, when a user opens `start` or `callback`, then the answer is 404 and no `state` row is written or deleted, and the overview has `oauthAvailable` false for that source (REQ-097).
- Given a `state` of one source, when it comes to the callback of another source, then AIAD saves nothing and redirects to step 1 with `oauth=failed` (REQ-068).
- Given a provider with PKCE, when the callback exchanges the code, then it sends the verifier of its own sign-in. Given a `state` row without a verifier for such a provider, then AIAD saves nothing and redirects with `oauth=failed`. No log and no response holds the verifier (REQ-068, REQ-070).
- Given the overview, when a provider is enabled and has its three settings, then `oauthAvailable` of its source is true; otherwise it is false (REQ-097).
- Given the callback of each source, then the response has `Cache-Control: no-store` and `Referrer-Policy: no-referrer`, and the `web` access log holds the callback path without the query string (REQ-070).
- `docs/api/openapi.yaml` has the `{source}` routes.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_notion_oauth.py tests/admin/test_oauth_routes.py tests/compliance/test_nginx_callback_log.py`

## Dependencies
- AIAD-491

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
- 2026-12-17 (main-session): done -> in_review
- 2026-12-17 (main-session): Batch approval: on 2026-12-17 the Tech Lead approved one batch pull request for AIAD-491, 492, 493, 468 and 469 (one commit for each task, PR 431), so the 400-line aim and the one-branch-per-task rule do not apply to this pull request.
- 2026-12-17 (main-session): in_review -> done
