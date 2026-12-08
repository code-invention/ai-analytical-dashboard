# AIAD-406: Add the rename and delete dialogs for an AIAD client on the client mapping screen

**Story:** AIAD-29 · **Requirement IDs:** REQ-017, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2 (rank 333, directly after AIAD-402)
**Risk:** risk:low — UI over existing registry APIs (AIAD-291); no backend change, no migration, no personal data. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-402
**Branch:** `feat/AIAD-406-client-rename-delete-dialogs` off `development` · **Approx. changed lines:** 200 · **Tokens:** ≈1.3M
**Planned:** 2026-12-08 (planner). Split from AIAD-402 (Tech Lead 2026-12-08), which is part 2 of the AIAD-191 split.

## Goal
On the client mapping screen, an Admin renames an AIAD client and deletes an AIAD client, each in a dialog.

## Context
- AIAD-191 adds the route `frontend/src/routes/admin/mapping/clients.tsx`, the Admin guard, the API hooks in `frontend/src/features/mapping/api.ts` and the suggestions table. AIAD-402 adds the AIAD clients table (with one actions cell per row), the unlinked records table and "Create client" in `frontend/src/features/mapping/ClientMapping.tsx`. Read them first and extend them. Copy goes into `frontend/src/features/mapping/strings.ts`, tests into `frontend/src/features/mapping/mapping.test.tsx`, and the dialog states into `frontend/e2e/a11y.spec.ts`.
- **First draft to reuse:** the local branch `wip/AIAD-191-part2` (commit `3fa4b873`, in the main clone, not on `origin`) holds a first draft of the full screen. Its `frontend/src/features/mapping/ClientDialogs.tsx` has the `RenameDialog` and `DeleteDialog`. Its `api.ts` has `useRenameClient` and `useDeleteClient`. Its `strings.ts` and `mapping.test.tsx` have the dialog copy and tests. Take only those pieces: `git diff origin/development wip/AIAD-191-part2 -- frontend/src/features/mapping`. The draft is not reviewed: check it against this brief. If the branch is not there, build from this brief.
- APIs (no backend change; contracts in `docs/api/openapi.yaml`, code in `backend/src/aiad/admin/registry.py`, brief `docs/tasks/AIAD-291.md`):
  - `PATCH /api/admin/registry/clients/{id}` with `{name}` renames (204). 404 "Not found" (gone), 409 "Name taken", 422 empty name. The name is 1 to 200 characters after trimming.
  - `DELETE /api/admin/registry/clients/{id}` deletes (204), 404 gone. The delete also removes the links of the client (its source records become unlinked again), its link suggestions, and the client of its projects (`core.admin_delete_registry_record`, migration `0030`). The delete dialog says this in plain words.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-017`, `### REQ-076`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, toast, forms and validation), `docs/design/boards/06-interaction-states.png` (input and error states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Use the dialog and toast components in `frontend/src/components/ui/` (AIAD-369). Do not add a second dialog component.
- Accessibility: WCAG 2.1 AA (REQ-076) and WCAG 2.2 criteria 2.4.11 (focus not obscured) and 2.5.8 (target size at least 24 × 24 CSS px) (OQ-55 a). Focus moves into a dialog when it opens and back to the trigger when it closes. The name field has a visible label, and its error is linked to it. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/features/mapping/strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, client name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines (estimate ≈200). If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The clients table, the unlinked records table and "Create client" (AIAD-402).
- "Link to a client" (AIAD-404 and AIAD-405).
- Unlink one source record from a client.
- Rename or delete a project (AIAD-387).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a client, when the Admin renames it in the rename dialog, then the new name shows in the clients table and a toast confirms it (REQ-017).
- [ ] Given an empty name or a 409 "Name taken", then an error shows at the field and the dialog stays open (REQ-017).
- [ ] Given a client, when the Admin confirms the delete dialog, then the client leaves the table and its linked records show as unlinked again; the dialog says this before the Admin confirms; Cancel changes nothing (REQ-017).
- [ ] Given a 404 on rename or delete, then the tables reload, the dialog closes and a plain message says that the client does not exist anymore.
- [ ] Screenshots in the PR body of the rename dialog, a field error and the delete dialog at 1280 px width and at 200% browser zoom, each next to the matching crop of board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The route with each open dialog is in the axe-core suite of AIAD-187 (`frontend/e2e/a11y.spec.ts`; axe in Chromium; end-to-end tests in Chromium and Firefox) with 0 serious or critical violations; a keyboard-only walk through both dialogs passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (`REQ-017` or `REQ-076` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/mapping && npx playwright test e2e/a11y.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-406 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
