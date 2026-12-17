---
key: AIAD-489
type: story
title: REQ-099 Connect Asana with OAuth
status: backlog
parent: AIAD-363
labels:
  - backend
  - frontend
  - risk:high
---
As an Admin, I want to connect Asana when I sign in to Asana and approve the access, so that I do not create and copy a token.

## Acceptance criteria
- Given step 1 for Asana in an environment that has the Asana app settings, when the dialog shows it, then it offers "Connect with Asana" first and "Use an API key instead". Given an environment without these settings, when the dialog shows step 1, then it shows the token field only.
- Given the request from AIAD to Asana, when AIAD asks for scopes, then it asks for `workspaces:read`, `projects:read` and `tasks:read` only. It asks for no write scope and no scope for user details (REQ-002, REQ-067).
- Given "Connect with Asana", when the Admin signs in and approves the access, then Asana sends the Admin back to step 2 of the same dialog, and the test runs (REQ-090). The Admin types no token and no address, and AIAD finds the workspace (REQ-098).
- Given the Asana OAuth path, when it runs, then the state, storage, stop and token-end criteria of REQ-096 apply in the same way. When the access ended, the card says "The Asana access ended. Connect Asana again."
- Given a return from Asana with an error (for example a company that blocks the app), when AIAD receives it, then AIAD saves nothing, step 1 says that the connection did not work and that AIAD saved nothing, and "Use an API key instead" stays available.
- Given an Asana access token, which lives for one hour, when a sync, a first import, a connection test or a list in the dialog needs the access, then AIAD gets a new token without an action of the Admin. A first import that runs longer than one hour finishes, and a connection test one hour or more after the sign-in passes.
- Given the sign-in button, when the dialog shows it, then the help text says: "Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company." (decision D2, OQ-58).
- Given the request from AIAD to Asana, when AIAD starts the sign-in, then it uses PKCE with the S256 method (decision D5, ADR-009 Amendment 2026-12-17).

## Notes
- Requirement: REQ-099 in docs/requirements.md (user story). Added 2026-12-17 (Tech Lead decision: each source connects in the easiest way; main session).
- Priority: Should (proposed, OQ-59). PRD reference: 4.1, 4.11.
- **Depends on:** ADR-009 Amendment 2026-12-17 (AIAD-511), the shared OAuth module (AIAD-491 to AIAD-494, AIAD-468) and a registered Asana app (AIAD-502).
- Tasks: AIAD-503 and the external item AIAD-502. Briefs in docs/tasks/.

## Definition of done
Tests tagged [REQ-099], docs, reviewed, deployed to Dev.

## Log
- 2026-12-17 (main-session): created
