# Operations runbook

Status date: 2026-12-15. Scope: the AI Analytical Dashboard (AIAD).
Readers: IT Operations and the delivery team.

## Read this first

- Only the Dev stack exists. No Staging stack and no Production stack exist yet.
- The Production deploy workflow is guarded and cannot deploy yet. See `deploy.md`, section 5.
- There is no working Production deploy, and nobody has tested a rollback.
- There is no Production secret, no Gate 4 approval and no restore into a live environment.
- IT Operations has not reviewed this runbook.
- IT Operations has not done a restore walk-through.
- Only the Tech Lead approves a Production deploy. Agents never deploy Production.

## Files

| File | What it covers |
|---|---|
| `deploy.md` | Environments, the deploy flow per environment, rollback status, migrations, secrets and rotation at handover |
| `backup-restore.md` | Nightly backup, monthly restore test, RTO timing, bucket region check |
| `alerts.md` | Each alert: trigger, receiver and response. Uptime report status |
| `onboarding.md` | Tenant onboarding and the operator commands that run as `aiad_owner` |
| `../runbook.md` | Dev deploy order, redeploy, image scan gate, reconcile, data status, and the sign-in connections (provider apps, the nine settings, an ended access). `deploy-dev.yml` links to it |

`docs/runbook.md` and `docs/runbook/` are two separate paths. Keep both.

## How to run a `docker compose` command on the VM

`.env` belongs to the deploy user with mode `600`, so another user cannot run Compose in the stack folder. `sudo` drops an exported `IMAGE_TAG`, so pass it with `env`. Each `docker compose` command in this runbook for the Dev stack has this full form:

```
cd /opt/stacks/aiad-dev
sudo -u deploy-dev env IMAGE_TAG=<deployed sha> docker compose <command>
```

## Open items at 2026-12-15

1. IT Operations document review: not done. AIAD-481, due before Gate 4.
2. IT Operations restore walk-through: not done. The REQ-074 restore check is open. AIAD-481, due before Gate 4.
3. Production deploy: it waits for Gate 4, the Production stack and the Production secrets. AIAD-99 must be `done` before anybody adds a Production secret (AIAD-216).
4. Staging: no stack. `promote-staging.yml` cannot deploy until the stack exists.
5. Rollback to an older commit: steps in `deploy.md`, section 6, not tested on the VM.
6. Restore into a live Production stack: no script and no tested procedure. `restore.sh` is a test only. See `backup-restore.md`.
7. Secret rotation owners: name them at handover. See `deploy.md`.
8. Alerts not in code: disk, container restart, monthly uptime report, AI usage and cap alerts. See `alerts.md`.
9. Added 2026-12-17: the Tech Lead registered the sign-in apps at Asana (AIAD-502) and Atlassian (AIAD-506); the HubSpot app is not registered (AIAD-504). The Asana sign-in is open when its three settings are set. The sign-in for Jira and HubSpot is closed in code. See `../runbook.md`, "Sign-in connections".

## Names not checked against the example env file

`deploy/.env.example` could not be read while this runbook was written. A permission rule denies it.
The env var names in this runbook come from `deploy/compose.yaml` and `backend/src/aiad/config.py`.
Check each name against `deploy/.env.example` before handover.

Placeholders such as `<tenant>`, `<bucket>` and `<sha>` stand for real values. Do not put real values or secrets in this runbook.

## Related documents

- `docs/architecture.md`: sections 8 (security), 9 (PII inventory), 10 (observability), 11 (topology), 12 (environment variables).
- `project/decisions/adr-009-app-secrets-on-the-vm.md`: secrets on the VM.
- `project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`: Production deploy.
- `project/decisions/adr-011-environments-and-deploy-flow.md`: environments and deploy flow.
- `deploy/README.md`: IT Operations set-up of a VM.
