---
key: AIAD-318
type: task
title: "Restyle the Client 360 page: client header, stat cards and section cards"
status: done
parent: AIAD-42
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2112
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/221
---
## Goal
Client 360 looks like dashboard template A: a page header with the client name and one badge per linked source, a row of stat cards (hours in the range, open deals, delivery health, linked records), and each source section as a card with a header, a table or chart, and a compact empty state for "no linked record". Today it is a stack of plain boxes.

Brief: [docs/tasks/AIAD-318.md](../../tasks/AIAD-318.md) · Requirements: REQ-030, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-318-client-360-ui`

## Areas likely touched
- `frontend/src/features/client360/Client360View.tsx` (split into small components in the same folder if it passes 250 lines), `frontend/src/features/client360/strings.ts`, `frontend/src/features/client360/client360.test.tsx`, `frontend/src/routes/clients/$id.tsx` (only for the page container), new `frontend/e2e/screens/aiad-318.spec.ts`.

## Acceptance checks
- Given a client with all four sources linked, when Client 360 opens, then it shows the header with the client name and four "linked" source badges, four stat cards, the hours chart, the TeamOS summary, the deals table and delivery health (REQ-030).
- Given a tenant without an enabled Jira connector (no `jira` entry in `/api/freshness`), when Client 360 opens, then it has no Jira badge, no delivery health stat card and no delivery health card, and the stat row has 3 cards (REQ-030).
- Given a tenant without an enabled HubSpot connector (no `hubspot` entry in `/api/freshness`), and also while that call loads or fails, when Client 360 opens, then it has no HubSpot badge, no open deals stat card and no deals table card, and the linked records stat card does not count HubSpot (REQ-030).
- Given an enabled Jira connector and a client without a Jira link, when the page opens, then the Jira badge says "no linked record" and the delivery health card shows the compact empty state with the REQ-030 text (REQ-030).
- Given a 404 or a failed call, when the page opens, then it shows `ErrorState` (retry) or the existing not-found text.

## Dependencies
- AIAD-313
- AIAD-314

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): brief updated: board screenshot files; hide the Jira badge and the delivery health parts when the Jira connector is not enabled (Tech Lead, docs/plan.md §13)
- 2026-12-04 (planner): brief updated: hide the HubSpot (Deals) parts when the HubSpot connector is not enabled; fixed REQ-032 "at risk" thresholds accepted until AIAD-44; decision source of the Jira rule (Tech Lead decision 2026-12-04, relayed by the Orchestrator; docs/plan.md §13)
- 2026-12-04: ready -> in_progress
- 2026-12-04: in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
