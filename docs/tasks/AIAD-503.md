# AIAD-503: Asana OAuth: provider entry, read scopes and sign-in texts

**Story:** AIAD-489 · **Requirement IDs:** REQ-099, REQ-068, REQ-070, REQ-076 · **Labels:** backend, frontend · **Estimate:** S
**Risk:** risk:high — OAuth sign-in of a new provider (auth). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-492, AIAD-493, AIAD-468, AIAD-469, AIAD-494, AIAD-500, AIAD-502
**Branch:** `feat/AIAD-503-connect-with-asana` off `development` · **Approx. changed lines:** 150
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
An Admin connects Asana with "Connect with Asana": sign in, approve, done. The Admin types no token, and AIAD finds the workspace. The values marked (C) for Asana are confirmed with the registered app.

## Context
- The provider entry `asana` is in the table since AIAD-491, and the dialog shows the button for a source with `oauthAvailable` since AIAD-494. This task adds the Asana texts, the tests of the whole path, and the check with the real app.
- Scopes: `workspaces:read projects:read tasks:read`. PKCE with S256.
- Check with the registered app (AIAD-502): the authorize and token formats, if the refresh token rotates, the revoke call (does it accept the refresh token, and does the revoke of the first refresh token leave the access of a second sign-in with the same account in use), and that the three scopes cover each call of the connector, of the access test and of the dialog lists (no 403). Write the results into the PR body for the provider table of ADR-009.
- Texts: "Connect with Asana", the help text of decision D2, "You stopped the Asana connection. AIAD saved nothing.", the failed text, and "The Asana access ended. Connect Asana again."
- The Tech Lead can decide to build with fake transports before AIAD-502 is done, as for Notion (AIAD-384). The check with the real app then stays open on AIAD-502. In that case the flag `enabled` of `asana` stays false (ADR-009 Amendment 2026-12-17, item 1): the first "Done when" item stays open, and a second, small change sets the flag to true after the check with the real app passes.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-099`, `### REQ-068`, `### REQ-070`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
- Design: `docs/architecture.md` §5.3 (Asana source) and §5.4 (sign-in connections); ADR-009 Amendment 2026-12-17. The ADR wins over this brief where they differ. Research and provider facts: `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The browser never receives a token (REQ-068). No token, code, verifier, client secret or key in a log, an audit row or a response (REQ-070).
- Read-only access to each source: GET requests only, apart from the POST paths that a source documents as read-only search (REQ-002, REQ-067).
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. They set the brand (colours, fonts, tone). Use the shared components and the semantic tokens of the design system in `frontend/src/components/ui/`: no raw hex colour, font or arbitrary spacing. Never write `#` plus 3 to 8 hex digits in frontend source, also not in a comment (`src/design-tokens.test.ts`).
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field) (OQ-55 a). A status shows as text and a dot, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in the feature `strings.ts` files, English, ASD-STE100 (short sentences, active voice). The PR body shows each new text for review.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Tech Lead.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- A scope for user details; Asana people (decision D1).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the provider entry `asana`, then this task sets its flag `enabled` to true, and with the three settings the overview has `oauthAvailable` true for it. Without the settings it is false. The check with the registered app follows on Dev at once; if it fails, the flag goes back to false (ADR-009, note of 2026-12-17; REQ-099).
- [ ] Given an environment with the Asana app settings, then step 1 for Asana offers "Connect with Asana" first and "Use an API key instead" (REQ-099).
- [ ] Given `start` for Asana, then the request asks for `workspaces:read`, `projects:read` and `tasks:read` only and uses PKCE with S256 (REQ-099).
- [ ] Given an approved sign-in (fake Asana), then AIAD stores the tokens encrypted, the Admin returns to step 2, the test passes, and step 3 shows the workspace without a typed value (REQ-099, REQ-068).
- [ ] Given an error return from Asana, then AIAD saves nothing, step 1 says so, and "Use an API key instead" stays available (REQ-099).
- [ ] Given an Asana access token that is older than one hour (moved clock), then a connection test and a first import work without an action of the Admin (REQ-099).
- [ ] Given the workspace list and the project list of step 3, when the stored Asana access is older than one hour or Asana answers 401, then AIAD refreshes once under the lock, the list loads, and no token value is in the response (REQ-099, REQ-070).
- [ ] Given a refresh that Asana refuses, then the card says "The Asana access ended. Connect Asana again." (REQ-099).
- [ ] Given the check with the registered app, then the PR body says if the revoke call accepts the refresh token, and if the revoke of the first refresh token leaves the access of a second sign-in with the same account in use. When it does not, the provider table says that AIAD does not revoke on a replacement for Asana (REQ-099, REQ-095).
- [ ] Given the check with the registered app on Dev, then the PR body has the confirmed values, and no token, code or client secret is in the PR, a log or a screenshot (REQ-070).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-099")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, with a short list of the differences to the design system and why.
- [ ] The changed dialog or page is in the axe-core suite (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID in the Vitest or Playwright title (for example `REQ-099`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Run the full `npx vitest run` before the push, not only the changed folder.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin && cd ../frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-503 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
