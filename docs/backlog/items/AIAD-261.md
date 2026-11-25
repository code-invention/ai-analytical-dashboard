---
key: AIAD-261
type: task
title: "Fix '# secret' placeholders: own-line markers in .env.example, CI-only
  e2e secrets, settings reject them"
status: done
parent: AIAD-82
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
rank: 1545
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/101
---
## Goal
Security fix, Tech Lead request of 2026-11-25. In an env file, Docker Compose reads `KEY=<spaces># secret` as the value `# secret`. `deploy/.env.example` marks secrets that way, so a secret that an operator leaves blank becomes the public string `# secret`, and `SESSION_SECRET` then passes the "must be set outside dev" check. After this task, no secret can be `# secret`: the app refuses to start on such a value, the e2e stack has explicit CI-only secrets, and `.env.example` has the marker on its own comment line (Tech Lead step: agents cannot read or edit that file).

Brief: [docs/tasks/AIAD-261.md](../../tasks/AIAD-261.md) · Requirements: REQ-070, REQ-068 · ADR-009 · Sprint: 1 · Branch: `fix/AIAD-261-env-secret-placeholders`

## Areas likely touched
- `backend/src/aiad/config.py`, `backend/tests/test_config_placeholders.py` (new)
- `deploy/compose.e2e.yaml`
- `deploy/.env.example` (Tech Lead step on the same branch; agent deny rule)

## Acceptance checks
- `Settings` raises a `ValueError` that names the variable, not the value, when any secret value starts with `#` (after leading whitespace), in every `AIAD_ENV`.
- The CI `e2e-stack` job is green with secrets from `deploy/compose.e2e.yaml`, also after the Tech Lead's `.env.example` change makes every secret empty.
- Every `# secret` marker in `deploy/.env.example` is on its own line; every secret line is `KEY=`.
- The Tech Lead has checked the real Dev and Staging `.env` for the same pattern (AIAD-112).

## Dependencies
None.

## Log
- 2026-11-25 (planner): created
- 2026-11-25 (planner): backlog -> ready
- 2026-11-25 (backend-engineer): ready -> in_progress
- 2026-11-25 (orchestrator): in_progress -> in_review
- 2026-11-25 (orchestrator): in_review -> done
