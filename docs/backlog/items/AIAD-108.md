---
key: AIAD-108
type: task
title: Create deploy/compose.yaml and deploy/.env.example from architecture §12
  (Gate 2 decision 10)
status: done
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-1
estimate: M
rank: 1050
---
## Goal
IT Operations gets one Compose file for every environment and a names-only `.env.example`, so that each environment is its own Compose project with its own database, volumes, networks and limits.

Brief: [docs/tasks/AIAD-108.md](../../tasks/AIAD-108.md) · Requirements: REQ-084, REQ-070, REQ-068, REQ-062 · Sprint: 1 · Branch: `feat/AIAD-108-compose-and-env-example`

## Areas likely touched
- `deploy/compose.yaml`: services `web`, `api`, `worker`, `db` (postgres 16 + pgvector image pinned by digest), `migrate` (one-off `api` image, profile `migrate`, owner role); networks `proxy` (external, IT Ops), `app` (internal: true; web and api only), `internal` (internal: true; api, worker, db), `egress` (api, worker); volumes `db-data`, `uploads`
- `deploy/.env.example`: every name from architecture §12 (Compose level, database, api, AI provider, worker), names only, `# secret` comments on S rows
- `deploy/README.md`: how IT Ops copies the files and sets limits per environment

## Acceptance checks
- Given `docker compose --env-file deploy/.env.example -f deploy/compose.yaml config`, when it runs, then it succeeds.
- Given the file, when a reviewer reads it, then only `web` and `api` share the `app` network and `db` has no route to `proxy` or `egress`.
- Given `.env.example`, when compared with architecture §12, then every name is present and no value is filled for a secret.

## Dependencies
- AIAD-104
- AIAD-105

## Log
- 2026-11-10 (planner): created
- 2026-11-11: Tech Lead 2026-11-11: keep the IT Ops contract (AIAD-100) for Dev and Staging: deploy <sha>, IMAGE_TAG; only Production by digest (AIAD-231)
- 2026-11-12 (DevOps Engineer): backlog -> in_progress
- 2026-11-12 (orchestrator): in_progress -> in_review
- 2026-11-12 (orchestrator): PR #17: https://github.com/code-invention/ai-analytical-dashboard/pull/17. The CI step for docker compose config moves to AIAD-109 (its brief adds the compose check to CI).
- 2026-11-12 (orchestrator): in_review -> done
