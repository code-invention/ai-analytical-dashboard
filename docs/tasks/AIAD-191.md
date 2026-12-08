# AIAD-191: Build the client mapping screen, part 1: link suggestions with confirm and reject

**Story:** AIAD-29 · **Requirement IDs:** REQ-017, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2 (rank 331)
**Risk:** risk:low — UI over existing APIs (AIAD-157, AIAD-291). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-157, AIAD-139, AIAD-291
**Branch:** `feat/AIAD-191-client-mapping-screen` off `development` · **Approx. changed lines:** 380
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. **Split:** 2026-12-08 (planner, Tech Lead decision): part 1 here, part 2 AIAD-402 and AIAD-406. No build task starts before the Tech Lead approves the planning PR.

## Goal
An Admin opens the client mapping screen, sees the client link suggestions with reason and confidence, and confirms or rejects them.

**Scope: part 1 of 2 (Tech Lead 2026-12-08, the full task is too large for one PR).** This task holds the route, the API hooks, the suggestions table with Confirm and Reject, the Admin guard, and the axe route entry. Part 2 is AIAD-402 (`docs/tasks/AIAD-402.md`: the AIAD clients table and "Create client" from an unlinked record) and AIAD-406 (`docs/tasks/AIAD-406.md`: the rename and delete dialogs).

## Context
- Narrowed on 2026-12-07 (Tech Lead: pull AIAD-191 into sprint 2, at least the clients part): this task is the client part. The project part and the people part are their own sprint-3 tasks.
- APIs (no backend change): `GET /api/admin/link-suggestions`, `POST /api/admin/link-suggestions/{id}/confirm` and `.../reject` (`backend/src/aiad/admin/links.py`, AIAD-157; 404 = suggestion gone, 409 = decided already). Contracts in `docs/api/openapi.yaml`. The registry client APIs (`backend/src/aiad/admin/registry.py`, AIAD-291) are for AIAD-402; add only the hooks this part uses.
- Files: route `frontend/src/routes/admin/mapping/clients.tsx` (new), `frontend/src/router.tsx`, feature folder `frontend/src/features/mapping/` (`api.ts`, `ClientMapping.tsx`, `strings.ts`, `mapping.test.tsx`), and the route entry in `frontend/e2e/a11y.spec.ts`. Admin only: the route reads the signed-in user with `useMe` (`frontend/src/api/me.ts`) and renders the screen only when `roles` includes `admin`. For any other user it renders the page header and an `ErrorState` with the title "Only Admins can map clients." and the text "Ask an Admin of your workspace to open this page." (`strings.ts` entries `adminOnly` and `adminOnlyBody`), and it does not mount the screen, so it sends no `/api/admin` request. The API also answers 403 to a non-Admin. No sidebar entry. The "Map clients" link in the Data sources page header is in AIAD-402, because the page comes with AIAD-202.
- MOCO scope note (2026-11-30): MOCO delivers no client records now.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-017`, `### REQ-076`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform, Settings → Integrations), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, badge, toast, card, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error, input states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field; no memory or transcription test) (OQ-55 a). A status shows as text and an icon, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/strings.ts` or the feature `strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The AIAD clients table and "Create client" from an unlinked record (AIAD-402); the rename and delete dialogs (AIAD-406).
- The "Map clients" link on the Data sources page (AIAD-402).
- Projects and people mapping (sprint 3).
- The bulk "Create clients from <source>" (Review clients task).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a signed-in Admin, when they open `/admin/mapping/clients`, then the screen shows the client link suggestions with the AIAD record, the source record, the reason and the confidence (REQ-017).
- [ ] Given a user without the Admin role, when they open the route, then the screen shows the message "Only Admins can map clients." with "Ask an Admin of your workspace to open this page.", sends no `/api/admin` request and shows no suggestions (REQ-017).
- [ ] Given a suggestion, when the Admin confirms it, then it leaves the list and a message says that the record is linked to the client; a rejected one leaves the list (REQ-017).
- [ ] Given two suggestions that link two records of one source to one client, when the Admin confirms both, then both links are stored (REQ-017, many-to-many).
- [ ] Given a confirm or reject that answers 404 or 409, then the list reloads and a plain message explains it.
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The new route or dialog is in the axe-core suite of AIAD-187 (Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-017")`, or `REQ-017` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/mapping && npx playwright test e2e/a11y.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-191 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
