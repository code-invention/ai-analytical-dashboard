# AIAD-405: Add "Link to a client" for an unlinked record on the client mapping screen

**Story:** AIAD-29 · **Requirement IDs:** REQ-017, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** 2 (rank 2905.8; Tech Lead 2026-12-08)
**Risk:** risk:low — UI over the AIAD-404 API; no backend change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-402, AIAD-404, AIAD-406 (AIAD-406 changes the same files: `ClientMapping.tsx`, `strings.ts`, `mapping.test.tsx`, `a11y.spec.ts`; the order avoids merge conflicts)
**Branch:** `feat/AIAD-405-link-record-to-client` off `development` · **Approx. changed lines:** 160 · **Tokens:** ≈0.6M
**Planned:** 2026-12-08 (planner), from the open point of the AIAD-191 split (`docs/tasks/AIAD-402.md`, "Open points").

## Goal
On the client mapping screen, an Admin links an unlinked source record to an AIAD client that exists already, so that one client can hold several records of one source without an AI suggestion (REQ-017).

## Context
- Screen: `frontend/src/routes/admin/mapping/clients.tsx`, feature folder `frontend/src/features/mapping/` (`ClientMapping.tsx`, `api.ts`, `strings.ts`, `mapping.test.tsx`). AIAD-191 adds the screen and the suggestions table; AIAD-402 adds the AIAD clients table and the unlinked records table with "Create client"; AIAD-406 adds the rename and delete dialogs. Add the new action next to "Create client" in the unlinked records table.
- API (AIAD-404; contract in `docs/api/openapi.yaml`): `POST /api/admin/registry/clients/{recordId}/links` with `{source, sourceId}` → 201 with the client `{id, name, links}`; 404 "Not found" (client gone), 404 "Source record not found", 409 "Already linked". The client list comes from `GET /api/admin/registry/clients` (hook from AIAD-402).
- Flow: "Link to a client" opens a dialog with one select of the AIAD clients (sorted by name) and the buttons "Link" and "Cancel". After a success, both tables reload and a toast says "<record> is linked to <client>.". When no AIAD client exists, the action is disabled with a short hint to create a client first.
- Requirement text: `docs/requirements.md`, `### REQ-017`, `### REQ-076`.
- Repository layout: `backend/`, `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, toast, forms and validation), `docs/design/boards/06-interaction-states.png`. Use the semantic tokens only. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Use the dialog and toast components in `frontend/src/components/ui/`. There is no select component there: use a native `<select>` with the semantic tokens, as `frontend/src/features/dashboards/AddWidgetDialog.tsx` does. No new dependency.
- Accessibility: WCAG 2.1 AA (REQ-076), WCAG 2.2 criteria 2.4.11 and 2.5.8 (OQ-55 a). The select has a visible label; focus moves into the dialog and back to the trigger. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/features/mapping/strings.ts`, English, ASD-STE100.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- Link records to projects (AIAD-387 can reuse the AIAD-404 API later).
- Unlink or move a linked record.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an unlinked record and an AIAD client, when the Admin selects "Link to a client", chooses the client and selects "Link", then the record leaves the unlinked table, the client shows the new link, and a toast confirms it (REQ-017).
- [ ] Given a client with one record of a source, when the Admin links a second record of the same source, then the client shows both links (REQ-017).
- [ ] Given a 409 or a 404 answer, then both tables reload and a plain message explains what happened; the dialog closes.
- [ ] Given no AIAD client, then the action is disabled and a hint says to create a client first.
- [ ] Screenshots in the PR body of the dialog, the disabled state and the toast at 1280 px width and at 200% browser zoom, each next to the matching crop of board 05 or board 06, with a short list of the differences and why.
- [ ] The route with the open dialog is in the axe-core suite of AIAD-187 (`frontend/e2e/a11y.spec.ts`; axe in Chromium; end-to-end tests in Chromium and Firefox) with 0 serious or critical violations; a keyboard-only walk through the dialog passes (REQ-076).
- [ ] Tests carry their requirement ID (`REQ-017` or `REQ-076` in the Vitest or Playwright title). Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/mapping && npx playwright test e2e/a11y.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-405 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
