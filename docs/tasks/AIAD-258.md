# AIAD-258: Docs: run the Entra group-map command with the deployed IMAGE_TAG; group naming AIAD-<Tenant>-<Role>

**Story:** AIAD-62 · **Requirement IDs:** REQ-052 (docs only) · **Labels:** docs · **Estimate:** S · **Sprint:** 1
**Risk:** risk:low (documentation only). No agent runs `git push`; the Tech Lead pushes.
**Depends on:** none
**Branch:** `docs/AIAD-258-group-map-docs` off `development`
**ADRs:** ADR-004, ADR-011

## Goal
1. The "Entra group map" section of `backend/README.md` gives a command that works when it is run by hand on the VM.
2. The docs that describe future groups use the naming convention `AIAD-<Tenant>-<Role>`, for example `AIAD-CodeInvention-Management`.

## Context
- Tech Lead decision 2026-11-24, from the IT Operations run of AIAD-257 on Dev.
- `deploy/compose.yaml` requires `IMAGE_TAG` (`${IMAGE_TAG:?...}`); only `deploy/deploy.sh` exports it (the 40-hex commit SHA). The `.env` placeholder makes compose try to pull an image from ghcr.io without a login. So `docker compose run --rm migrate aiad tenant-groups set ...` fails by hand.
- The working form is `IMAGE_TAG=<deployed sha> docker compose run --rm migrate aiad tenant-groups set <tenant> <management|admin> <group-object-id>`, run in the stack directory on the VM.
- IT Operations created new groups named `AIAD-<Tenant>-<Role>`. The old groups "AIAD Management – Code Invention" and "AIAD Admin – Code Invention" (AIAD-101 log) are no longer assigned to the app.
- Never write group object IDs or account names in the repository.

## Changes
1. `backend/README.md`, "Entra group map": add `IMAGE_TAG=<deployed sha>` to the command and explain how to find the deployed SHA on the VM. Check this against `deploy/deploy.sh` and `deploy/compose.yaml`. A likely way is the image tag of the running api container: `docker inspect --format '{{.Config.Image}}' <api container>`, or the tag that `docker compose ps` shows. Name only a method you confirmed from those files.
2. Future-tense docs: change the group names to the `AIAD-<Tenant>-<Role>` convention in `docs/architecture.md` (OQ-11 row), `docs/tasks/AIAD-225.md` and its item, and the acceptance-check wording in `docs/backlog/items/AIAD-64.md`, `docs/backlog/items/AIAD-124.md` and `docs/tasks/AIAD-124.md`.
3. Do not rewrite history log lines (for example the AIAD-101 log). Add a log line to AIAD-101 instead: "2026-11-24: IT Operations replaced the groups with AIAD-<Tenant>-<Role> (for example AIAD-CodeInvention-Management); the old groups are no longer assigned to the app (AIAD-257)."

## Done when
- `node scripts/backlog.mjs check` and `node scripts/validate-project.mjs` pass.
- ASD-STE100 style. Local commits only.
