---
key: AIAD-219
type: task
title: "External: IT Operations endpoint security review before Gate 4 (OQ-38)"
status: backlog
parent: AIAD-76
labels:
  - qa
  - risk:high
  - sprint-3
  - external
estimate: S
rank: 3290
---
## Goal
IT Operations (Eshref Shala) reviews TLS, headers, open ports (external scan shows only 80 and 443), routes without auth, the SSH set-up and the OWASP checklist results; high or critical findings block Gate 4.

Brief: [docs/tasks/AIAD-219.md](../../tasks/AIAD-219.md) · Requirements: REQ-064, REQ-068 · Sprint: 3 · Owner: IT Operations (external)

## Areas likely touched
- `docs/security/review-pack.md` (results section)

## Acceptance checks
- No open high or critical finding at Gate 4 (REQ-064).
- External port scan shows only 80 and 443; Dev and Staging refuse connections from outside the office and VPN (REQ-068).

## Dependencies
- AIAD-218
- AIAD-216

## Log
- 2026-11-10 (planner): created
