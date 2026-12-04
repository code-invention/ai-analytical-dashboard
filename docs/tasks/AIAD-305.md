# AIAD-305: Show Client 360 source records as links to the source systems

**Story:** AIAD-42 · **Requirement IDs:** REQ-030 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:medium — Changes a public API contract (`GET /api/clients/{id}/360`) and renders URLs built from connector config and source IDs as links. The `safeHref` allowlist (http/https only) and server-side URL building mitigate script and open-redirect URLs. No auth logic, no migration, no new personal data, no config change.
**Depends on:** AIAD-183 (Client 360 page, PR #195, done), AIAD-182 (360 API, PR #191, done); AIAD-318, AIAD-321 (added 2026-12-04: AIAD-318 restyles `Client360View.tsx` and AIAD-321 changes `features/client360/api.ts` first)
**Branch:** `feat/AIAD-305-client360-source-links` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)
**Origin:** PR #195 review (head f48fad9), Tech Lead check and finding 1. The Tech Lead accepted plain text for now (2026-12-03) and asked for this follow-up.

## Goal
Each entry of `links[]` in `GET /api/clients/{id}/360` carries `url` (an https URL to the record in the source system, or `null`). The Client 360 page shows each entry with a URL as a link. An entry without a URL stays plain text. Then REQ-030 "links to the source records" is met for MOCO, Jira and TeamOS.

## Context
- Backend today: `backend/src/aiad/dashboards/client360.py`, `client_360()`. `_LINKS` reads `entity_type, source, source_id, link_name` from `curated.v_client_360_link` (migration `backend/migrations/versions/0032_v_client_360.py`). Each entry is `{"source", "sourceId", "name"}`. `_API_SOURCE` maps the table name `notion` to the API name `teamos`. Client-level links come from HubSpot and TeamOS; project-level links come from MOCO and Jira.
- Route: `backend/src/aiad/api/clients.py` (`get_client_360`, `TenantSession`, Management only). Tests: `backend/tests/api/test_client360.py`.
- Base URLs:
  - `app.connector.config->>'baseUrl'` per tenant and source holds `https://<host>` for MOCO (`*.mocoapp.com`) and Jira (`*.atlassian.net`). `validate_base_url` in `backend/src/aiad/sync/http.py` checks it on save. `aiad_app` reads `app.connector` (see `backend/src/aiad/api/freshness.py`, `backend/src/aiad/admin/connectors.py`). Read it in the same tenant session, one query for all sources.
  - TeamOS (Notion) and HubSpot have fixed API hosts (`fixed_base_url` in `backend/src/aiad/sync/factories.py`). An API host is not a web UI host.
- URL rules (build the URL in the backend only; never take a URL from record content):
  | Source (API name) | Level | URL | When `null` |
  |---|---|---|---|
  | `moco` | project | `<baseUrl>/projects/<sourceId>` | no connector row or no valid `baseUrl` |
  | `jira` | project | `<baseUrl>/browse/<sourceId>` (`sourceId` is the project key, `backend/src/aiad/connectors/jira/core_mapping.py`) | no connector row or no valid `baseUrl` |
  | `teamos` | client | `https://www.notion.so/<sourceId without hyphens>` | `sourceId` is not a Notion page ID (32 hex digits after removing hyphens) |
  | `hubspot` | client | always `null` in this task | the web URL needs the HubSpot portal ID and region host, which AIAD does not store |
  - Pass `baseUrl` through `validate_base_url(source, base_url)` again when you read it, and build the URL from the normalised origin that it returns (`https://<host>`), never from the raw stored string. On `InvalidBaseUrlError`, the URL is `null`.
  - Showing the MOCO and Jira host to Management users is deliberate. Until now no API returned `baseUrl` (see the `_filters` docstring in `backend/src/aiad/admin/connectors.py`: "`baseUrl` and `areas` never leave the database"; that docstring describes the admin filters endpoint and stays true). This task returns only the normalised origin, inside source links, on the Management-only 360 endpoint. Say this in the PR body.
  - Percent-encode `sourceId` as one path segment (`urllib.parse.quote(source_id, safe="")`).
  - Check the MOCO and Jira web URL patterns against their public web UI docs. If a pattern is not certain, return `null` for that source and say so in the PR.
- Contract: `docs/api/openapi.yaml`, schema `Client360`, `links.items`: add `url: { type: [string, "null"], format: uri }` and document the rule "https only, built by the server, null when unknown".
- Frontend today: `frontend/src/features/client360/Client360View.tsx`, component `Links`, shows `{source}: {name ?? sourceId} {sourceId}` as text. The TeamOS section already renders `p.url` through `safeHref` with `aria-label={cs.openLink(p.title)}`. Use the same pattern for links. Types: `frontend/src/features/client360/api.ts` (`Client360['links']`). Strings: `frontend/src/features/client360/strings.ts`. Tests: `frontend/src/features/client360/client360.test.tsx`.
- Accessibility (REQ-076): the link text names the record (not "click here"), the link has visible focus styles (`text-text-link underline`, as in the TeamOS section), and the source ID stays visible as text.
- Requirement text: `docs/requirements.md` (`### REQ-030`). Design: `docs/architecture.md` §2 (api: Client 360) and §8 OWASP A10 (no free user-supplied URLs).
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `eval/cases/`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Files to change
- `backend/src/aiad/dashboards/client360.py`
- `backend/tests/api/test_client360.py`
- `docs/api/openapi.yaml`
- `frontend/src/features/client360/api.ts`, `Client360View.tsx`, `strings.ts` (only if a new string is needed), `client360.test.tsx`

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR. Use synthetic hosts such as `https://synthetic.mocoapp.com` and `https://synthetic.atlassian.net`.
- MOCO scope is reduced (Management 2026-11-30): only users, absences and time entries (and the projects they reference). Do not add other MOCO data to fixtures or examples.
- Keep the existing keys `source`, `sourceId` and `name`; `url` is additive. Keep the `{"status": "no_linked_record"}` sections unchanged.
- Read only `config->>'baseUrl'` from `app.connector`; never read or return credentials.
- The frontend renders a link only through `safeHref`. If you open links in a new tab, add `rel="noopener noreferrer"`.
- No new migration, no new view, no new config field, no new dependency.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.

## Out of scope
- HubSpot record links. They need the HubSpot portal ID (a connector config change). Add a comment on the item that REQ-030 stays partial for HubSpot until a follow-up item stores the portal ID; the Orchestrator tells the Tech Lead.
- Links on deals, delivery rows or hours persons.
- Changes to `curated.v_client_360_link` or the connector settings screen.

## Done when
- [ ] Given a client with a confirmed MOCO project link and a MOCO connector with `baseUrl` `https://synthetic.mocoapp.com`, when I call `GET /api/clients/{id}/360`, then that entry has `url` `https://synthetic.mocoapp.com/projects/<sourceId>` (REQ-030).
- [ ] Given a confirmed Jira project link with key `SYN`, when I call the endpoint, then the entry has `url` `<baseUrl>/browse/SYN`.
- [ ] Given a confirmed TeamOS client link with a Notion page ID, when I call the endpoint, then the entry has a `https://www.notion.so/<32 hex>` URL.
- [ ] Given a HubSpot link, when I call the endpoint, then its `url` is `null`.
- [ ] Given a MOCO or Jira link and no `app.connector` row for that source, when I call the endpoint, then its `url` is `null`.
- [ ] Given a stored `baseUrl` that fails `validate_base_url` (for example `http://synthetic.mocoapp.com` or `https://evil.example`), when I call the endpoint, then its `url` is `null`.
- [ ] Given a MOCO or Jira `sourceId` that contains `/`, `?` or `#`, when I call the endpoint, then `url` is on the connector host and the ID is percent-encoded in one path segment (for example `SYN%2F1%3Fa%23b`).
- [ ] Given a TeamOS `sourceId` that is not 32 hex digits after removing hyphens, when I call the endpoint, then its `url` is `null`.
- [ ] Given a link with a URL, when the Client 360 page renders, then it shows a link with an accessible name that names the record. Given a link with `url: null` or a non-http(s) URL such as `javascript:alert(1)`, then it shows plain text.
- [ ] `docs/api/openapi.yaml` documents `url` in `Client360.links.items`.
- [ ] Tests: pytest and Vitest; names contain REQ-030. Coverage >= 80% on changed lines. Every new test carries its requirement ID (pytest `@pytest.mark.req("REQ-030")`, Vitest in the title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_client360.py && cd ../frontend && npm test -- client360`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-305 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
