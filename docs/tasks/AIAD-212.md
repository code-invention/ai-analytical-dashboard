# AIAD-212: Build the onboarding checklist screen

**Story:** AIAD-97 · **Requirement IDs:** REQ-085, REQ-088, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-211, AIAD-202, AIAD-376
**Branch:** `feat/AIAD-212-onboarding-checklist-screen` off `development`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`)

## Goal
Admins see and complete the checklist per tenant; incomplete items show in text and block the connector screen with an explanation.

## Context
- Files to change or add:
  - `frontend/src/routes/admin/onboarding.tsx`, test file
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-085`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.
- **Scope change (planner 2026-12-07, REQ-085 and REQ-088 changed by the Tech Lead on 2026-12-07):** each open data step of the checklist links to its place: "Connect the sources" and "Run the first import" to `/admin/data-sources`, "Review clients" to `/admin/data-sources/$source/review-clients` (AIAD-376), "Standard dashboards" to `/admin/data-sources`. On the Data sources page (AIAD-202), while a configuration item is open, "Connect" is not available on any card, and the page says in text which items are open, with a link to the checklist (REQ-088, last criterion).

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform, Settings → Integrations), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, badge, toast, card, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error, input states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field; no memory or transcription test) (OQ-55 a). A status shows as text and an icon, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/strings.ts` or the feature `strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an incomplete checklist, when the connector screen opens, then it explains the block (REQ-085).
- [ ] Given an open configuration item, then no card offers "Connect" and the Data sources page names the open items with a link to the checklist (REQ-088).
- [ ] Given open data steps, then each links to its place on the Data sources page (REQ-085).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The new route or dialog is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: Vitest; names contain REQ-085. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-085")`, or `REQ-085` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- onboarding`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-212 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
