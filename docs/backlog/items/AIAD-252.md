---
key: AIAD-252
type: task
title: Remove the brotli-libs CVE-2026-111497 exception by 2026-12-18
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
rank: 1500
---
## Goal
The frontend runtime image `nginx-unprivileged:1.31-alpine` ships brotli-libs 1.2.0-r1, which carries critical CVE-2026-111497 (fixed in 1.2.1-r0). No fixed base image exists yet. The Tech Lead accepted this as an exception until 2026-12-18 (AIAD-251). Remove it by pinning a base image digest with brotli-libs >= 1.2.1-r0.

Brief: [docs/tasks/AIAD-252.md](../../tasks/AIAD-252.md) · Sprint: 1 · Branch: `chore/AIAD-252-brotli-exception`

**Expiry (ADR-016):** the exception expires after 2026-12-18. If this item is not `done` on 2026-12-11, the Orchestrator escalates to the Tech Lead. The Orchestrator lists this item and the date in every `/sprint` status until it is `done`.

## Areas likely touched
- `frontend/Dockerfile`

## Acceptance checks
- The pinned base image has brotli-libs >= 1.2.1-r0 (Trivy shows no CVE-2026-111497).

## Dependencies
- AIAD-251

## Log
- 2026-11-19 (orchestrator): created (Tech Lead decision 2026-11-19)
- 2026-11-23 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01 (devops-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> done
