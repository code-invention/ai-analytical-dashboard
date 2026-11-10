---
key: AIAD-96
type: story
title: REQ-084 Isolate environments on the shared VM
status: backlog
parent: AIAD-12
labels:
  - devops
  - risk:high
---
As an IT Operations admin, I want Dev, Staging and Production to be separate on the shared VM, so that a problem in one environment does not affect or expose another.

**Requirement:** Each environment is its own Compose project with its own database, volumes, networks and environment file. Every service has CPU and memory limits and `restart: unless-stopped`. `db` sits only on an internal network. No service publishes a port. Dev and Staging get the same hardening as Production.

**Target:** Starting limits: Production 2 vCPU and 6 GB, Staging 1 vCPU and 4 GB, Dev 1 vCPU and 4 GB. 0 published ports on any service (Compose config check). 0 network paths from one environment's services to another environment's `db`.

## Acceptance criteria
- Given the Compose configuration, when CI checks it, then no service publishes a port and every service has limits and a restart policy.
- Given the Dev `api` container, when it tries to connect to the Staging or Production `db`, then the connection fails.

## Notes
- Requirement: REQ-084 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 7.

## Definition of done
Tests tagged [REQ-084], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
