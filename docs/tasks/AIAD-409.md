# AIAD-409: Show access_rejected, not not_readable, when Notion rejects the TeamOS token for a pasted database link

**Story:** AIAD-356 · **Requirement IDs:** REQ-091, REQ-090 · **Labels:** backend · **Estimate:** S · **Sprint:** 2 (rank 320.6)
**Risk:** risk:low — One new failure class and one message on an Admin read endpoint. No write, no migration, no auth or configuration change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-409-notion-link-access-rejected` off `development` · **Approx. changed lines:** 80 (tests included) · **Tokens:** ≈0.5M
**Planned:** 2026-12-08 (planner), from the PR #288 review (AIAD-371, head 4d99b1a, finding 5). Bug details: `docs/backlog/items/AIAD-409.md`.

## Goal
When Notion answers 401 to the database read of a pasted link, `POST /api/admin/connectors/teamos/resolve-link` answers 422 with `failureClass: access_rejected` and a message that tells the Admin to connect TeamOS again with a new token. A 400, 403 or 404 keeps its current class.

## Context
- Why: a 401 means that the saved token is revoked or not valid. Today `read_database` maps it to `not_readable`, and the message tells the Admin to share the database with the AIAD connection. That does not fix the token. AIAD-403 added `SourceAccessRejected` for sync runs, not for the link flow.
- The connect dialog step that shows this message comes with AIAD-374 (rank 323, `backlog`). It reads the 422 contract from `docs/api/openapi.yaml`. Merge this fix first, so the dialog shows the correct message from the start.
- `backend/src/aiad/connectors/teamos/connector.py`:
  - `DatabaseFailure = Literal["not_a_database", "not_readable", "excluded_page"]` (about line 69): add `"access_rejected"`.
  - `read_database` (about lines 171-192): return `"access_rejected"` for a 401, before the check `if response.status_code in (400, 401, 403, 404): return "not_readable"`. Remove 401 from that tuple. Keep the order: the excluded-page check and the page-answer check stay first.
- `backend/src/aiad/admin/access_messages.py`, `LINK_FAILURES` (about line 44): add
  `"access_rejected": "TeamOS did not accept the saved token. Copy a new token from Notion and connect TeamOS again."`
- `backend/src/aiad/admin/connectors.py`, `resolve_teamos_link` and `_link_failure` (about lines 770-815): no change is expected, because `_link_failure` reads `LINK_FAILURES[failure_class]`.
- `docs/api/openapi.yaml`, resolve-link 422 (about lines 1165-1176): add `access_rejected` to the `failureClass` enum and to the description.
- Tests: `backend/tests/admin/test_teamos_databases.py`. Reuse the fake Notion transport of that file.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-091`, `### REQ-090`.

## Constraints
- English, ASD-STE100. The message holds no secret, no source ID and no status code (REQ-090, REQ-070). Log lines stay as they are.
- No new dependency. One PR into `development`, Conventional Commits, under 400 changed lines. Do not change a Tech Lead merge path.

## Out of scope
- A 401 on `GET /api/admin/connectors/teamos/databases` (it still answers 502). Step 3 opens right after a passed test, so a rejected token there is rare.
- The other PR #288 findings (tests, OpenAPI wording, httpx logger): AIAD-413.
- Any frontend change.

## Done when
- [ ] Given a stored TeamOS access and a fake Notion that answers 401 to `GET /v1/databases/<id>`, when an Admin posts a database link to resolve-link, then the answer is 422 with `failureClass: access_rejected` and the new message (REQ-091, REQ-090).
- [ ] Given a fake Notion that answers 403, or 404 without a page answer, then the answer stays 422 with `not_readable` (REQ-091).
- [ ] `docs/api/openapi.yaml` lists `access_rejected` for the resolve-link 422.
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_teamos_databases.py`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-409 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
