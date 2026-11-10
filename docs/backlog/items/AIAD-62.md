---
key: AIAD-62
type: story
title: REQ-050 Sign in with Microsoft Entra ID
status: backlog
parent: AIAD-10
labels:
  - backend
  - frontend
  - risk:high
---
As a Management user, I want to sign in with my company Microsoft account, so that I need no extra password and access follows company rules.

## Acceptance criteria
- Given a user without a session, when the user opens any AIAD page or API path except `/health`, then AIAD sends the user to the Entra ID login.
- Given a successful login, when AIAD creates the session, then the browser receives only an httpOnly, Secure session cookie and no access or refresh token.
- Given a signed-in user, when the user signs out, then AIAD ends the session on the server.
- Given Dev, Staging and Production, when someone opens them, then each requires the same Entra login.

## Notes
- Requirement: REQ-050 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.10, 5.

## Definition of done
Tests tagged [REQ-050], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
