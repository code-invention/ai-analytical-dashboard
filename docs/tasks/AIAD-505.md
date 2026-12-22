# AIAD-505: HubSpot OAuth: provider entry, read scopes, sign-in texts and the lookup answer

**Story:** AIAD-362 · **Requirement IDs:** REQ-097, REQ-006, REQ-039, REQ-068, REQ-070 · **Labels:** backend, frontend · **Estimate:** M
**Risk:** risk:high — OAuth sign-in of a new provider (auth). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-492, AIAD-493, AIAD-468, AIAD-469, AIAD-494, AIAD-504
**Branch:** `feat/AIAD-505-connect-with-hubspot` off `development` · **Approx. changed lines:** 250
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
An Admin connects HubSpot with "Connect with HubSpot". The sync of owners, companies and deals works with the OAuth access. The agent lookup answers "The source is not available." for an OAuth access. The values marked (C) for HubSpot are confirmed.

## Context
- `docs/architecture.md` §5.4 "HubSpot with OAuth"; ADR-009 Amendment 2026-12-17, item 3.
- Check with the registered app (AIAD-504): the host of the token path `/oauth/v3/token`, if HubSpot documents PKCE, if the refresh token rotates, if a revoke call exists (then: does it accept the refresh token, and does the revoke of the first refresh token leave the access of a second sign-in with the same account in use), and the label of the user permission that an install needs. Write the results into the PR body for the provider table of ADR-009.
- The access token lives 30 minutes. AIAD-493 and AIAD-468 give the refresh.
- Agent tool `live_lookup_hubspot` (`backend/src/aiad/agent/tools/live_lookup.py`, `live_lookup` in `backend/src/aiad/connectors/hubspot/connector.py`): with `kind = 'oauth'` it returns "The source is not available." and sends no request, because the three scopes do not cover contacts, notes, emails, meetings and calls (decision D6).
- Help text: the text of decision D2. It also names the HubSpot role that the Admin needs, with the label that HubSpot shows. The check with the registered app confirms that label first (expected: a super admin, or a user with the permission to install apps). The text does not ship with a label that is not confirmed.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-097`, `### REQ-006`, `### REQ-039`, `### REQ-068`, `### REQ-070`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- The lookup scopes (decision D6).
- A listing in the HubSpot marketplace.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the provider entry `hubspot` and a passed check with the registered app, then this task sets its flag `enabled` to true, and with the three settings the overview then has `oauthAvailable` true for it. Before the check passes it is false also with the settings (REQ-097).
- [ ] Given an environment with the HubSpot app settings, then step 1 for HubSpot offers "Connect with HubSpot" first and "Use an API key instead" (REQ-097).
- [ ] Given `start` for HubSpot, then the request asks for these four scopes only: `oauth`, `crm.objects.owners.read`, `crm.objects.companies.read` and `crm.objects.deals.read` (`oauth` and the three scopes of the sync, decision D6) (REQ-097, REQ-006).
- [ ] Given an approved sign-in (fake HubSpot), then AIAD stores the tokens encrypted, the Admin returns to step 2, and the test names owners, companies and deals (REQ-097, REQ-068).
- [ ] Given a HubSpot source with an OAuth access, when the sync runs for longer than 30 minutes (moved clock), then it ends with success (REQ-097).
- [ ] Given a HubSpot source with an OAuth access, when the agent calls `live_lookup_hubspot`, then the answer is "The source is not available." and no request goes to HubSpot. With an API key access the lookup works as before (REQ-039).
- [ ] Given step 1 for HubSpot, then the help text names the HubSpot role with the label that the check with the registered app confirmed (REQ-097).
- [ ] Given the check with the registered app, then the PR body says if HubSpot has a revoke call. With a revoke call, the provider table gets it, and the PR body says if the call accepts the refresh token and if the revoke of the first refresh token leaves the access of a second sign-in with the same account in use. When it does not, the provider table says that AIAD does not revoke on a replacement for HubSpot (REQ-097, REQ-095).
- [ ] Given the check with the registered app on Dev, then the PR body has the confirmed values, and no token, code or client secret is in the PR, a log or a screenshot (REQ-070).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-097")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, with a short list of the differences to the design system and why.
- [ ] The changed dialog or page is in the axe-core suite (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID in the Vitest or Playwright title (for example `REQ-097`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Run the full `npx vitest run` before the push, not only the changed folder.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin tests/agent/tools/test_live_lookup_moco_hubspot.py tests/connectors/hubspot && cd ../frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-505 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
