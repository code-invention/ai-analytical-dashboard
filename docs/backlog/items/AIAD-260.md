---
key: AIAD-260
type: task
title: "Docs: REQ-052 group names and a draft ADR-004 amendment
  (AIAD-<Tenant>-<Role>)"
status: done
parent: AIAD-62
labels:
  - docs
  - risk:low
  - sprint-1
estimate: S
rank: 1536
---
## Goal
REQ-052 uses the group naming convention `AIAD-<Tenant>-<Role>`, and ADR-004 has a draft amendment for the Tech Lead to sign. Tech Lead decision 2026-11-24. Brief: [docs/tasks/AIAD-260.md](../../tasks/AIAD-260.md) · Sprint: 1 · Branch: `docs/AIAD-260-group-names-req-adr`

## Areas likely touched
- `docs/requirements.md` (REQ-052), `project/decisions/adr-004-authentication-and-authorization.md`

## Acceptance checks
- REQ-052 story and acceptance criteria use `AIAD-<Tenant>-Management` and `AIAD-<Tenant>-Admin`.
- ADR-004 has one amendment line, marked DRAFT, that needs the Tech Lead's signature.

## Dependencies
AIAD-258.

## Log
- 2026-11-24 (orchestrator): created
- 2026-11-24 (orchestrator): backlog -> in_progress
- 2026-11-24 (orchestrator): in_progress -> done
