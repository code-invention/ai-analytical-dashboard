# AIAD-509: MOCO guided key: account name, three steps and a button that opens MOCO

**Story:** AIAD-490 · **Requirement IDs:** REQ-100, REQ-089, REQ-076 · **Labels:** frontend · **Estimate:** S
**Risk:** risk:low — Texts and one form field in the connect dialog; the API and the stored access do not change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-511
**Branch:** `feat/AIAD-509-moco-guided-key` off `development` · **Approx. changed lines:** 150
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. This task needs no decision of ADR-009. Its PR opens only after the Tech Lead merges the specification PR (AIAD-511), because REQ-100 and this item exist only there and the priority of REQ-100 is open (OQ-59).

## Goal
Step 1 for MOCO asks for the account name only, shows three numbered steps with the menu names of MOCO, and has a button that opens the MOCO account in a new tab.

## Context
- Design: `docs/architecture.md` §5.4 "MOCO guided key". Frontend only: `POST /api/admin/connectors/moco/connect` keeps its body `{baseUrl, secret}`. The page builds `baseUrl` as `<name>.mocoapp.com`.
- `frontend/src/features/data-sources/connect.ts`: `SOURCE_FIELDS.moco`, the host pattern and `validate`. `connect-strings.ts`: the MOCO texts. `ConnectDialog.tsx`: step 1.
- Field "Account name" with `.mocoapp.com` shown after it, example `example`. A pasted full address (`example.mocoapp.com` or `https://example.mocoapp.com/`) becomes the account name.
- Steps: 1. Open "Settings > Extensions > API & Webhooks" in MOCO. 2. Create an account API key with read-only access. 3. Paste the key in the field below.
- Button "Open MOCO": opens `https://<name>.mocoapp.com` in a new tab (`rel="noopener noreferrer"`), and its name says that a new tab opens. It is not available without a valid account name. A direct link to the API page follows only after a person confirms in a MOCO account that the link is stable.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-100`, `### REQ-089`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
- Design: `docs/architecture.md` §5.3 (Asana source) and §5.4 (sign-in connections); ADR-009 Amendment 2026-12-17. The ADR wins over this brief where they differ. Research and provider facts: `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. They set the brand (colours, fonts, tone). Use the shared components and the semantic tokens of the design system in `frontend/src/components/ui/`: no raw hex colour, font or arbitrary spacing. Never write `#` plus 3 to 8 hex digits in frontend source, also not in a comment (`src/design-tokens.test.ts`).
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field) (OQ-55 a). A status shows as text and a dot, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in the feature `strings.ts` files, English, ASD-STE100 (short sentences, active voice). The PR body shows each new text for review.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Tech Lead.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- A change of the API or of the stored access.
- The MOCO areas (REQ-086).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given step 1 for MOCO, then it shows the account name field with `.mocoapp.com` after it, the three steps and the key field, and no field for a full address (REQ-100).
- [ ] Given a pasted full address, when the Admin leaves the field, then the field holds the account name only (REQ-100).
- [ ] Given a valid account name, then "Open MOCO" opens the account in a new tab; given an empty or wrong name, then the button is not available (REQ-100).
- [ ] Given an account name of the wrong form or an empty key, when the Admin selects "Next", then a message shows next to the field and the dialog stays on step 1 (REQ-089).
- [ ] Given valid values, when the Admin selects "Next", then the request body is `{baseUrl: "<name>.mocoapp.com", secret}` as today, and steps 2 to 4 do not change (REQ-100).
- [ ] Given a keyboard user and a screen reader, then the steps are a numbered list, the suffix belongs to the field description, and the button says that a new tab opens (REQ-076).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, with a short list of the differences to the design system and why.
- [ ] The changed dialog or page is in the axe-core suite (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID in the Vitest or Playwright title (for example `REQ-100`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Run the full `npx vitest run` before the push, not only the changed folder.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-509 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
