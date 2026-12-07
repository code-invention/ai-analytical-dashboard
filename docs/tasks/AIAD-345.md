# AIAD-345: Runbook: run seed-dashboards with docker compose run migrate and IMAGE_TAG set

**Story:** AIAD-41 · **Requirement IDs:** REQ-029 · **Labels:** devops, docs · **Estimate:** S · **Sprint:** not planned (the Tech Lead assigns it)
**Risk:** risk:low — Documentation only, no code, no configuration change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `docs/AIAD-345-seed-dashboards-runbook` off `development`

## Goal
`docs/runbook.md` tells an operator how to run `aiad seed-dashboards <tenant>` on a VM, with a command that works: the one-off `migrate` service with `IMAGE_TAG` set to the deployed commit SHA.

## Context
- Fact (main session, 2026-12-07): the VM `.env` holds only the placeholder `IMAGE_TAG` (`deploy/.env.example`: `IMAGE_TAG=0000000000000000000000000000000000000000`). `deploy/deploy.sh` exports the real SHA (`export IMAGE_TAG="$sha"`) only while a deploy runs. A hand-run `docker compose` command without `IMAGE_TAG` uses the placeholder image tag, so it fails.
- `deploy/compose.yaml`: every api-image service uses `ghcr.io/.../api:${IMAGE_TAG:?...}`. The `migrate` service (profile `migrate`) has `AIAD_OWNER_DB_PASSWORD`, which `seed-dashboards` needs (the owner role). `deploy.sh` runs it as `docker compose run --rm migrate`.
- The command to document has this shape: `IMAGE_TAG=<deployed SHA> docker compose run --rm migrate aiad seed-dashboards <tenant>`, run in the stack directory of the environment (for example `/opt/stacks/aiad-<env>`). Verify the shape against `deploy/compose.yaml` and `backend/src/aiad/cli.py` (`seed-dashboards`).
- Where to read the deployed SHA: the JSON summary line of the last deploy (`"sha"`), or the image tag of the running `api` container (`docker compose ps --format json` or `docker inspect`). Document one way that IT Operations can use without a secret.
- The current text is the section "Management Overview dashboard (AIAD-184)" in `docs/runbook.md`: it shows only `aiad seed-dashboards <tenant>`.
- PR #252 (AIAD-185, Capacity and Delivery dashboard) may add a re-seed line to `docs/runbook.md`. On 2026-12-07 its file list does not include `docs/runbook.md`. If it adds one before this task starts, extend that text; do not write a second version.

## Constraints
- Docs only: no change to `deploy/`, the CLI or the image.
- No real SHA of an environment, no secret and no `.env` value in the runbook. Use placeholders.
- Simplified Technical English (ASD-STE100), as the rest of the runbook.
- One PR into `development`, Conventional Commits.

## Out of scope
- Automatic seeding in the deploy script.
- Anything else; note it as a comment on the item.

## Done when
- [ ] The runbook section gives one copy-paste command with `IMAGE_TAG` set, says where to read the deployed SHA, and says why the `.env` value does not work (REQ-029).
- [ ] The command names a service and a CLI command that exist: `migrate` in `deploy/compose.yaml`, `seed-dashboards` in `backend/src/aiad/cli.py`.
- [ ] End-to-end check: `IMAGE_TAG=0000000000000000000000000000000000000000 docker compose -f deploy/compose.yaml --env-file deploy/.env.example --profile migrate config --services | grep -x migrate`
- [ ] CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-345 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
