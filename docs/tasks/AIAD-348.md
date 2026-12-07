# AIAD-348: Fix the Clients empty state: registry clients come from an Admin, not from a TeamOS sync

**Story:** AIAD-42 · **Requirement IDs:** REQ-030 · **Labels:** frontend · **Estimate:** XS · **Sprint:** 2 (rank 324). Tech Lead 2026-12-07 via main session: part of the Data sources page plan (REQ-030 changed on 2026-12-07).
**Risk:** risk:low — Copy and one role-dependent text in the frontend. No API, auth or data change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-348-clients-empty-state` off `development`

## Goal
The empty state of the Clients page tells the user how clients get there today.

## Context
- Fact (main session, 2026-12-07): on Dev the Clients list is empty. The list reads `curated.v_entity_name` with `source = 'aiad'` only, and no AIAD registry client exists yet. TeamOS clients are source records only.
- Since AIAD-291, an Admin creates registry clients from source records through the Admin registry API: `GET /api/admin/registry/clients/unlinked-records` lists the source records, and `POST /api/admin/registry/clients` creates a client (`backend/src/aiad/admin/registry.py`). Nothing seeds them automatically. The frontend has no page for this yet: there is no `/unlinked-records` route. The mapping screen AIAD-191 comes later and adds the link.
- Today `frontend/src/features/client360/strings.ts:55` says `emptyBody: 'Clients appear after the first TeamOS sync.'`. That is wrong.
- The empty state renders in `frontend/src/routes/clients/index.tsx` (line 70). That route has no `user` prop: read the roles with `useMe()` (`@/api/me`, as `routes/__root.tsx:22` does) and check `roles.includes('admin')`, as `frontend/src/components/shell/TopBar.tsx:12` does.
- Design: read `design:` in `project/project.yaml`; use the existing empty-state component and tokens.

## Constraints
- English copy in `strings.ts`, Simplified Technical English.
- No new dependency, no API change.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- The link to the Data sources page: AIAD-376 adds it when the "Review clients" page exists (REQ-030 notes).
- Creating registry clients on Dev (the Tech Lead does it by hand; AIAD-327 step 6).

## Done when
- [ ] Given no registry client, when an Admin opens the Clients page, then the empty state says that no clients exist yet and that an Admin creates them from a data source. It shows no link yet (REQ-030).
- [ ] Given no registry client, when a non-Admin user opens the page, then the empty state says that an Admin creates the clients from the data sources, with no link to an Admin page (REQ-030).
- [ ] No text names a TeamOS sync. Tests carry REQ-030 in the name.
- [ ] End-to-end check: `cd frontend && npm test -- clients-list`
- [ ] Lint and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green.
- [ ] Item AIAD-348 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
