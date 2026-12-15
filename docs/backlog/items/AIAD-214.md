---
key: AIAD-214
type: task
title: Write the manual deploy-prod.yml with the actor guard (ADR-010, Gate 2
  decisions 1 and 2)
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-3
estimate: M
rank: 3240
pr: "396"
---
## Goal
`deploy-prod.yml` runs only on `workflow_dispatch` with a SHA; the job continues only if `github.actor == 'orges-ci'` and `github.triggering_actor == 'orges-ci'` (ADR-010 OQ-30 A; a re-run keeps the original `github.actor`), the ref is `main`, the SHA is on `main` and is the SHA Staging runs (`.sha` in `digests.json` of the newest successful deploy record of `promote-staging`, across all SHAs, as defined in AIAD-111; never the run's `head_sha`; there is no status command), and `project/decisions/gate-4.md` has `status: approved`; then it reads `digests.json` from the deploy record of the SHA (the newest `promote-staging` run that uploaded the artifact `digests-<sha>`, as defined in AIAD-111), runs `ssh deploy-prod@$AIAD_PROD_HOST "deploy <sha> <web-digest> <api-digest>"` with `AIAD_DEPLOY_KEY_PROD` and `AIAD_PROD_KNOWN_HOSTS`, and checks the public URL with an inline health check in the workflow YAML (for example `curl -fsS --retry 5 <prod URL>/health`). Production runs the images that `promote-staging` built for that SHA, by digest, never by tag (ADR-014 residual risk "Registry overwrite").

Brief: [docs/tasks/AIAD-214.md](../../tasks/AIAD-214.md) · Requirements: REQ-064, REQ-084 · Sprint: 3 · Branch: `ci/AIAD-214-prod-workflow-actor-guard` (Tech Lead decision 2026-12-10)

## Areas likely touched
- `.github/workflows/deploy-prod.yml`

## Acceptance checks
- When this PR merges, no Production secret exists in GitHub (repository, environment or organisation secret). The restricted agent credentials (AIAD-99) come before any Production secret is added (Tech Lead 2026-12-15, ADR-014).
- Given a run by another actor, when it starts, then it fails before any secret is used.
- Given the user `deploy-prod` and the command `deploy <sha>` without digests, when `deploy.sh` runs, then it exits 2 and runs no docker command (script test, ADR-014).
- Given the user `deploy-prod`, a valid SHA and two valid digests, when `deploy.sh` runs, then Compose pulls `web@<digest>` and `api@<digest>`, and no image reference uses a tag (script test, ADR-014).
- Given the user `deploy-prod` and a malformed digest (not `sha256:` + 64 hex), when `deploy.sh` runs, then it exits 2 and runs no docker command (script test, ADR-014).
- Given a re-run, by another actor, of a run that `orges-ci` dispatched, when it starts, then it fails before any secret is used (`github.triggering_actor` check).
- Given `gate-4.md` not approved, when it starts, then it fails (REQ-064).
- Given the workflow file, when the reviewer reads it, then no step runs a repository script or a local action (`uses: ./…`) from the deployed SHA, and the health check is inline (ADR-014).
- Given a run, when it starts the Production deploy, then it sends the digests from `digests.json` of the deploy record of the SHA (the newest `promote-staging` run that uploaded the artifact `digests-<sha>`, as defined in AIAD-111), and fails if the deploy record is missing or did not succeed (ADR-014).
- Given a deploy record that is in progress, expired or failed, when the Production workflow starts, then it fails before any secret is used (ADR-014).

## Dependencies
- AIAD-111
- AIAD-216

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): depends on AIAD-99 (PR #6 review round 3)
- 2026-11-11 (orchestrator): requirement added: no repository scripts from the deployed SHA (ADR-014 residual risk, PR #8 review round 1)
- 2026-11-11 (orchestrator): inline health check in the Goal; no local actions; deploy by digest from a separate Production package (ADR-014 residual risk, PR #8 review round 2)
- 2026-11-11: Production sends the digests from the promote-staging run artifact; no separate Production package (ADR-014, PR #8 review round 3)
- 2026-11-11: Tech Lead 2026-11-11: keep the IT Ops contract (AIAD-100) for Dev and Staging: deploy <sha>, IMAGE_TAG; only Production by digest (AIAD-231)
- 2026-11-11: Open from the last PR #10 review (14:44 UTC): an expired or in-progress deploy record fails the Production deploy; the SHA Staging runs = head_sha of the newest successful deploy record on main (text fixed).
- 2026-12-09 (orchestrator): Tech Lead 2026-12-09: write the workflow now. The Production setup by IT Operations stays on the external item AIAD-216; the first Production run follows there.
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-09 (orchestrator): AIAD-99 (external: agent credentials) is also a dependency: the brief makes it a condition for the merge. The workflow is written and reviewed now; the PR merges only after AIAD-99 is done, by the Tech Lead.
- 2026-12-10 (devops-engineer): ready -> in_progress
- 2026-12-10 (devops-engineer): Decisions: (1) Branch ci/AIAD-214-prod-workflow-actor-guard, not the brief name: Tech Lead decision 2026-12-10 (option a), the guard hook blocks every command with the workflow name. (2) Input is named sha. (3) Two jobs, guard (no secrets, actions:read) and deploy (production environment); each starts with an actor and ref check. (4) Gate 4, SHA-on-main and the deploy record are read through the API, no checkout of the deployed SHA. (5) The record is the newest promote-staging run by run_number that uploaded digests-<sha>; it must be completed and successful with an unexpired artifact; the SHA must also equal the .sha of the newest successful record across all SHAs. (6) deploy.sh Production form takes three words, exports AIAD_WEB_DIGEST, AIAD_API_DIGEST and COMPOSE_FILE; the stack folder needs compose.prod.yaml (IT Operations, AIAD-216; documented in deploy/README.md). (7) The workflow reads the secret AIAD_PROD_URL for the health check (new secret name, to add with the other Production secrets). (8) CI: actionlint also lints the Production workflow; a compose config check proves no tag in the override. Out of scope, for the Tech Lead: the runbook section on the Production deploy (docs/runbook.md) and the three secret names.
- 2026-12-10 (orchestrator): Tech Lead decision 2026-12-10 (in person): option (a): the branch name differs from the brief (ci/AIAD-214-prod-workflow-actor-guard), because the guard hook blocks every command that contains the workflow name; files with the name are edited with the file tools only. Merge gate stays: AIAD-99 must be done before this PR merges (brief). New secret name for the health check URL: AIAD_PROD_URL (Tech Lead adds it to the Production secrets).
- 2026-12-10 (orchestrator): in_progress -> in_review
- 2026-12-10 (devops-engineer): Review fix round 1: the Production user now skips the evaluation and the data and worker blocks in deploy.sh (the eval step came from my change: Production has no eval cases; AIAD-216 decides whether it gets any). The workflow prints a whitelist of summary keys and drops ssh stderr. The Staging-record check fails closed. Gate 4 is checked again in the deploy job.
- 2026-12-10 (planner): Tech Lead decision 2026-12-10 (in person): option (a). The branch is `ci/AIAD-214-prod-workflow-actor-guard` (PR #396), not the branch name of the first brief, because the guard hook blocks every shell command that contains the workflow file name. Agents change files that contain that name with the file tools only and keep the name out of shell commands and commit messages. The merge still waits for AIAD-99. The planner corrected the branch line and the end-to-end check of the brief (`actionlint` with no arguments).
- 2026-12-15: Development merged and review round 4 findings 2 and 3 fixed (PR #396): the deploy job checks again that the newest deploy record of the SHA is a success; the README limits the evaluation sentences to Dev and Staging. The merge still waits for AIAD-99.
- 2026-12-15: Tech Lead 2026-12-15 (main session): this PR no longer waits for AIAD-99; the two earlier log lines about that condition are replaced. AIAD-99 is due before any Production secret is added (ADR-014 amendment 2026-12-15, gate-3.md note). The repository, environment and organisation secrets hold no Production secret on 2026-12-15.
- 2026-12-15: Review round 5 (PR #396): the Gate 4 check reads only the frontmatter and needs decided_by; the SSH deploy step stops on the first error. The AIAD-99 condition is moved (PR #416, merged), so the merge no longer waits for it.
- 2026-12-15: in_review -> done
