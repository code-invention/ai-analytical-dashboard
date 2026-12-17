# AIAD-501: External: an Asana test workspace and a token on Dev (Tech Lead)

**Story:** AIAD-488 · **Requirement IDs:** REQ-098 · **Labels:** external · **Estimate:** S
**Risk:** risk:low — A test workspace with invented data; no production config. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
An Asana workspace for the test exists, and Dev has an Asana access for it, so the Asana import can run against the real Asana API one time before EW-Tec uses it.

## Context
- A free Asana workspace is enough. It holds invented projects and tasks only.
- The Tech Lead connects it on Dev on the Data sources page after AIAD-500 is on Dev. Before that, the build tasks use fake transports.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-098`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
- Design: `docs/architecture.md` §5.3 (Asana source) and §5.4 (sign-in connections); ADR-009 Amendment 2026-12-17. The ADR wins over this brief where they differ. Research and provider facts: `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.

## Constraints
- No value in the repository, a ticket, a PR, a prompt or a log. The comment names the environments only.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.

## Out of scope
- Code.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] The Tech Lead comments on this item: "workspace ready; connected on Dev" (no ID and no token). Then the item moves to `done`.
- [ ] Item AIAD-501 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
