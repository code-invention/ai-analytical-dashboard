# AIAD-348: Fix the Clients empty state: registry clients come from an Admin, not from a TeamOS sync

**Story:** AIAD-42 · **Requirement IDs:** REQ-030 · **Labels:** frontend · **Estimate:** XS · **Sprint:** not planned (the Tech Lead assigns it)
**Risk:** risk:low — Copy and one conditional link in the frontend. No API, auth or data change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-348-clients-empty-state` off `development`

## Goal
The empty state of the Clients page tells the user how clients get there today.

## Context
- Fact (main session, 2026-12-07): on Dev the Clients list is empty. The list reads `curated.v_entity_name` with `source = 'aiad'` only, and no AIAD registry client exists yet. TeamOS clients are source records only.
- Since AIAD-291, an Admin creates registry clients from source records (`POST /api/admin/registry/clients`, from the unlinked records page `/unlinked-records`). Nothing seeds them automatically. The mapping screen AIAD-191 comes later.
- Today `frontend/src/features/client360/strings.ts:55` says `emptyBody: 'Clients appear after the first TeamOS sync.'`. That is wrong.
- Read the roles of the session user the same way the shell navigation does (Admin items show only for Admins).
- Design: read `design:` in `project/project.yaml`; use the existing empty-state component and tokens.

## Constraints
- English copy in `strings.ts`, Simplified Technical English.
- No new dependency, no API change.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- The AIAD-191 mapping screen. When it ships, its task changes the link target.
- Creating registry clients on Dev (the Tech Lead does it by hand; AIAD-327 step 6).

## Done when
- [ ] Given no registry client, when an Admin opens the Clients page, then the empty state says that an Admin creates clients from source records, with a link to `/unlinked-records` (REQ-030).
- [ ] Given no registry client, when a non-Admin user opens the page, then the empty state says that an Admin must create clients first, with no Admin link.
- [ ] No text names a TeamOS sync. Tests carry REQ-030 in the name.
- [ ] End-to-end check: `cd frontend && npm test -- clients-list`
- [ ] Lint and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green.
- [ ] Item AIAD-348 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
