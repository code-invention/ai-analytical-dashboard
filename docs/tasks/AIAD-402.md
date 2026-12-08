# AIAD-402: Add the AIAD clients table to the client mapping screen: create a client from an unlinked record, rename and delete

**Story:** AIAD-29 · **Requirement IDs:** REQ-017, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2 (rank 332, directly after AIAD-191)
**Risk:** risk:low — UI over existing registry APIs (AIAD-291); no backend change, no migration, no personal data. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-191, AIAD-202
**Branch:** `feat/AIAD-402-client-mapping-registry-actions` off `development` · **Approx. changed lines:** 380 · **Tokens:** ≈1.3M
**Planned:** 2026-12-08 (planner). Part 2 of the AIAD-191 split (Tech Lead 2026-12-08: AIAD-191 is too large for one PR).

## Goal
On the client mapping screen, an Admin sees the AIAD clients with their linked source records and the unlinked source records. The Admin creates an AIAD client from an unlinked record, renames a client and deletes a client. The Data sources page header links to the screen ("Map clients").

## Context
- AIAD-191 (part 1) adds the route `frontend/src/routes/admin/mapping/clients.tsx`, the Admin guard, the API hooks in `frontend/src/features/mapping/api.ts`, the suggestions table in `frontend/src/features/mapping/ClientMapping.tsx`, the copy in `frontend/src/features/mapping/strings.ts`, the tests in `frontend/src/features/mapping/mapping.test.tsx` and the route entry in `frontend/e2e/a11y.spec.ts`. Read them first and extend them. Keep the layout and the section pattern of part 1.
- **First draft to reuse:** the local branch `wip/AIAD-191-part2` (commit `3fa4b873`, in the main clone, not on `origin`) holds a first draft of the full screen. Its `frontend/src/features/mapping/ClientDialogs.tsx` has the rename and delete dialogs, and `ClientMapping.tsx`, `api.ts`, `strings.ts` and `mapping.test.tsx` have the clients table, the unlinked records table and their tests. The draft also contains the part-1 code, so compare it with `development` after AIAD-191 merges and take only the part-2 pieces: `git diff origin/development wip/AIAD-191-part2 -- frontend/src/features/mapping`. The draft is not reviewed: check it against this brief. If the branch is not there, build from this brief.
- APIs (no backend change; contracts in `docs/api/openapi.yaml`, code in `backend/src/aiad/admin/registry.py`, brief `docs/tasks/AIAD-291.md`):
  - `GET /api/admin/registry/clients` → `[{id, name, links: [{source, sourceId, name}]}]`.
  - `GET /api/admin/registry/clients/unlinked-records` → `[{source, sourceId, name}]` (client records and HubSpot companies that no AIAD client links).
  - `POST /api/admin/registry/clients` with `{source, sourceId}` creates a client from an unlinked record and links it (201). 409 "Already linked" when another Admin linked the record first; 409 "Name taken" when a client has this name already.
  - `PATCH /api/admin/registry/clients/{id}` with `{name}` renames (204). 404 gone, 409 "Name taken", 422 empty name.
  - `DELETE /api/admin/registry/clients/{id}` deletes (204), 404 gone. The delete also removes the links of the client (its source records become unlinked again), its link suggestions, and the client of its projects (`core.admin_delete_registry_record`, migration `0030`). The delete dialog says this in plain words.
  - Every write queues a link suggestion run, so new suggestions can appear after a create.
- "Map clients" link: AIAD-202 adds the Data sources page: route `frontend/src/routes/admin/data-sources.tsx`, feature folder `frontend/src/features/data-sources/` (`strings.ts` for the link text). Add one "Map clients" link in its page header to `/admin/mapping/clients`. No sidebar entry.
- MOCO scope note (2026-11-30): MOCO delivers no client records now.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-017`, `### REQ-076`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Open points (planner decisions, 2026-12-08)
1. **Link an unlinked record to an existing client.** REQ-017 says that the Admin links several records of one source to one AIAD client. Today the Admin can do this only by confirming AI suggestions (AIAD-191). No API links an unlinked record to an existing client, and a rejected suggestion never comes back. So when the AI suggests nothing or the wrong client, the Admin cannot fix the link; "Create client" makes a second client instead. Decision: REQ-017 needs the direct link. It is two new tasks: AIAD-404 (backend API, risk:high, it adds a migration) and AIAD-405 ("Link to a client" action on this screen, depends on this task and AIAD-404). **Not in this task.** Do not add a "Link to a client" control here.
2. **"Map clients" link on the Data sources page.** The page comes with AIAD-202 (sprint 2, rank 319). Decision: this task depends on AIAD-202 and adds the link. `promote` starts this task only when AIAD-191 and AIAD-202 are both `done`.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform, Settings → Integrations), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, badge, toast, card, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error, input states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Use the dialog, toast and empty-state components in `frontend/src/components/ui/` (AIAD-369). Do not add a second dialog component.
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured) and 2.5.8 (target size at least 24 × 24 CSS px) (OQ-55 a). Focus moves into a dialog when it opens and back to the trigger when it closes. Each table has a caption. A status shows as text and an icon, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/features/mapping/strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, client name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. The draft diff for this part is about 480 lines; reuse the part-1 section pattern and the shared UI components to stay under 400. If it still grows past 400 lines, stop and tell the Orchestrator. The fallback split moves the rename and delete dialogs into their own task.
- Stack per ADR-001; no new runtime dependency; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- "Link to a client" for an unlinked record (AIAD-404 and AIAD-405).
- Create a client by name only (no source record). The API allows it, but REQ-017 does not need it on this screen.
- Unlink one source record from a client.
- Projects and people mapping (AIAD-387, AIAD-388).
- The bulk "Create clients from <source>" (Review clients, AIAD-375 and AIAD-376).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given AIAD clients, when the Admin opens the screen, then a table shows each client with its name and its linked source records (source and record name) (REQ-017).
- [ ] Given unlinked source records, then a table shows each record with its source and name and a "Create client" action (REQ-017).
- [ ] Given an unlinked record, when the Admin selects "Create client", then AIAD creates the client from it, the record leaves the unlinked table, the client shows in the clients table with the link, and a toast confirms it (REQ-017).
- [ ] Given a 409 "Already linked" or "Name taken" on create, then both tables reload and a plain message explains what happened.
- [ ] Given a client, when the Admin renames it in the rename dialog, then the new name shows; an empty name or a 409 "Name taken" shows an error at the field and keeps the dialog open (REQ-017).
- [ ] Given a client, when the Admin confirms the delete dialog, then the client leaves the table and its linked records show as unlinked again; the dialog says this before the Admin confirms; Cancel changes nothing (REQ-017).
- [ ] Given the Data sources page, then its header has a "Map clients" link that opens `/admin/mapping/clients`.
- [ ] Loading, empty and error states of both tables match board 06.
- [ ] Screenshots in the PR body of every new state (both tables, empty states, the rename and delete dialogs, a field error) at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The route with the clients table and with each open dialog is in the axe-core suite of AIAD-187 (`frontend/e2e/a11y.spec.ts`, Chromium and Firefox) with 0 serious or critical violations; a keyboard-only walk through every new control and dialog passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (`REQ-017` or `REQ-076` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/mapping && npx playwright test e2e/a11y.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-402 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
