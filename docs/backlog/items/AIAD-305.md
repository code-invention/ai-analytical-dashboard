---
key: AIAD-305
type: task
title: Show Client 360 source records as links to the source systems
status: done
parent: AIAD-42
labels:
  - frontend
  - backend
  - risk:medium
  - sprint-2
rank: 2258
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/251
---
## Goal
The Client 360 page (AIAD-183, PR #195) shows MOCO, HubSpot and Jira source records as plain text (`MOCO: <name> <sourceId>`), not as links, because `GET /api/clients/{id}/360` returns no source URL per link. Only TeamOS pages are links. REQ-030 asks for links to the source records, so REQ-030 stays partial until this item is done. The Tech Lead accepted plain text for now (2026-12-03, PR #195 `Tech Lead: approve`) and asked for this follow-up.

Scope: add a source URL to each entry of `links[]` in the 360 contract (`backend/src/aiad/dashboards/client360.py`, `docs/api/openapi.yaml`), built from the source system's base URL and the record ID, and render it in `frontend/src/features/client360/Client360View.tsx` through the existing `safeHref` (http/https only). A record without a URL stays plain text.

Risk: risk:medium. It changes a public API contract and renders URLs that come from connector config and source IDs as links (the `safeHref` allowlist mitigates script URLs). It adds no auth logic, no migration, no new personal data and no config.

Brief: [docs/tasks/AIAD-305.md](../../tasks/AIAD-305.md) · Requirements: REQ-030 · Sprint: 2 · Branch: `feat/AIAD-305-client360-source-links`

Source: PR #195 review (head f48fad9), Tech Lead check and finding 1. Related: AIAD-183, AIAD-182.

## Areas likely touched
- `backend/src/aiad/dashboards/client360.py`, `backend/tests/api/test_client360.py`, `docs/api/openapi.yaml`
- `frontend/src/features/client360/Client360View.tsx`, `frontend/src/features/client360/api.ts`, `frontend/src/features/client360/strings.ts`, `frontend/src/features/client360/client360.test.tsx`

## Acceptance checks
- Given a client with a confirmed MOCO project link and a MOCO connector with `baseUrl` `https://synthetic.mocoapp.com`, when I call `GET /api/clients/{id}/360`, then that entry has `url` `https://synthetic.mocoapp.com/projects/<sourceId>` (REQ-030).
- Given a confirmed Jira project link with key `SYN`, when I call the endpoint, then the entry has `url` `<baseUrl>/browse/SYN`.
- Given a confirmed TeamOS client link with a Notion page ID, when I call the endpoint, then the entry has a `https://www.notion.so/<32 hex>` URL.
- Given a HubSpot link, when I call the endpoint, then its `url` is `null`.
- Given a MOCO or Jira link and no `app.connector` row for that source, when I call the endpoint, then its `url` is `null`.
- Given a stored `baseUrl` that fails `validate_base_url`, when I call the endpoint, then its `url` is `null`.
- Given a MOCO or Jira `sourceId` that contains `/`, `?` or `#`, when I call the endpoint, then `url` is on the connector host and the ID is percent-encoded in one path segment.
- Given a TeamOS `sourceId` that is not 32 hex digits after removing hyphens, when I call the endpoint, then its `url` is `null`.
- Given a link with a URL, when the Client 360 page renders, then it shows a link with an accessible name that names the record. Given `url: null` or a non-http(s) URL, then it shows plain text.
- `docs/api/openapi.yaml` documents `url` in `Client360.links.items`.

## Dependencies
- AIAD-183
- AIAD-318
- AIAD-321

## Log
- 2026-12-03 (planner): created
- 2026-12-03 (planner): Created by the planner on Tech Lead request 2026-12-03 (PR #195 review finding 1; plain text accepted for now). Do not start: needs a brief first.
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): depends on AIAD-318, AIAD-321 (Tech Lead 2026-12-04: UI design tasks go first; AIAD-318 restyles `Client360View.tsx` and AIAD-321 changes `features/client360/api.ts` first); ready -> backlog until they are done
- 2026-12-04 (planner): ready -> backlog
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-07 (backend-engineer): ready -> in_progress
- 2026-12-07 (backend-engineer): in_progress -> in_review
- 2026-12-07 (backend-engineer): HubSpot record links are out of scope: they need the HubSpot portal ID (connector config change). REQ-030 stays partial for HubSpot until a follow-up item stores the portal ID. Orchestrator: tell the Tech Lead.
- 2026-12-07 (orchestrator): PR #251 review (APPROVE, head 5ee63a2) left two non-blocking findings, not fixed in this PR, for the planner: (1) minor: no Postgres integration test checks the new app.connector read under RLS (seed moco connector rows for two tenants and assert no cross-tenant baseUrl); (2) nit: frontend api.ts types url as optional although the server always sends it. Also open: HubSpot record links need the portal ID (REQ-030 partial).
- 2026-12-07 (orchestrator): in_review -> done
