---
key: AIAD-82
type: story
title: REQ-070 Keep secrets out of code, logs and prompts
status: backlog
parent: AIAD-12
labels:
  - devops
  - backend
  - risk:high
---
As an IT Operations admin, I want secrets to stay in the approved secret stores only, so that a leak of code or logs does not expose credentials.

**Requirement:** No secret appears in the repository, the Compose file, images, tickets, logs or AI prompts. App secrets per environment live only on the VM in `/opt/stacks/aiad-<env>/.env`, managed by IT Operations (pending ADR, OQ-02). Source credentials that Admins enter are stored encrypted.

**Target:** 0 findings of the secret scan on every PR; 0 secrets in a sample of application logs per release; file mode of each `.env` allows only the deploy user.

## Acceptance criteria
- Given a pull request, when CI runs the secret scan, then it finds no secret.
- Given application logs after a full sync and an AI session, when a test searches them for credential values, then it finds none.

## Notes
- Requirement: REQ-070 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 7.

## Definition of done
Tests tagged [REQ-070], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
