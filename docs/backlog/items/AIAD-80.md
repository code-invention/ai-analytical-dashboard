---
key: AIAD-80
type: story
title: REQ-068 Protect sessions and the network endpoints
status: backlog
parent: AIAD-12
labels:
  - backend
  - devops
  - risk:high
---
As a Management user, I want sessions and endpoints to follow a secure baseline, so that nobody can take over a session or reach internal services.

**Requirement:** Tokens stay on the server. The session cookie is httpOnly, Secure and SameSite. State-changing requests have CSRF protection. Dev and Staging are reachable only from the office network and company VPN. Only ports 80 and 443 are open to the internet. No database or admin UI is exposed.

**Target:** 0 tokens in browser storage or responses; 100% of state-changing endpoints reject requests without a valid CSRF check; an external port scan of the VM shows only 80 and 443.

## Acceptance criteria
- Given the browser after login, when a test inspects cookies, storage and responses, then it finds no access or refresh token.
- Given a network outside the office and VPN, when someone opens the Dev or Staging URL, then the connection is refused.

## Notes
- Requirement: REQ-068 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 7.

## Definition of done
Tests tagged [REQ-068], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
