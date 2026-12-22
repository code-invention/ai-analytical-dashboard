# Deploy

Status date: 2026-12-15. Only Dev has a stack.

## 1. Environments

| Environment | Stack folder on the VM | Deploy trigger | Status |
|---|---|---|---|
| Dev | `/opt/stacks/aiad-dev` | `deploy-dev.yml`: after a successful `ci` run on a push to `development` | The only stack that exists |
| Staging | `/opt/stacks/aiad-staging` | `promote-staging.yml`: 05:00 UTC, Monday to Friday, and manual runs | No stack. Section 4 describes the flow when the stack exists |
| Production | `/opt/stacks/aiad-prod` | `deploy-prod.yml`: manual runs only, by the Tech Lead | No stack. The guarded workflow exists but cannot deploy yet. Section 5 |

The stack folder is set by `deploy/deploy.sh` (`AIAD_STACKS_ROOT`, default `/opt/stacks`).

## 2. Dev deploy flow

1. A push to `development` starts `ci` (`.github/workflows/ci.yml`).
2. When `ci` ends, `deploy-dev` starts through `workflow_run`.
3. The `gate` job stops the run when the `ci` run is not a push on `development`, when `ci` did not succeed, or when the commit is not the tip of `development` (`deploy-dev.yml`).
4. The `build` job builds the `web` and `api` images from the commit. It pushes them with two tags: `<sha>` and `dev`.
5. The `scan` job scans both images by digest. A CRITICAL finding without a valid allowlist entry stops the run before `deploy`. See `../runbook.md`, "Image scan".
6. The `deploy` job runs in environment `dev`. It runs `ssh deploy-dev@<host> "deploy <sha>"`. It reads the JSON summary. It fails when `status` is not `ok`.

A manual run is `gh workflow run deploy-dev.yml --ref development`. A manual run deploys the tip of `development` only. See `../runbook.md`, "Dev deploy order".

## 3. What `deploy.sh` does on the VM

`deploy/deploy.sh` is the forced command of the SSH key. IT Operations installs it as `/usr/local/bin/aiad-deploy`, owned by root, mode `755`.

- Input on Dev and Staging: `SSH_ORIGINAL_COMMAND` must match `deploy <40 lowercase hex characters>`. On Production it must match `deploy <sha> <web digest> <api digest>`. Any other input exits 2.
- User: `deploy-dev` selects `dev`, `deploy-staging` selects `staging`, and `deploy-prod` selects `prod`. Any other user exits 2.
- Stack folder: `/opt/stacks/aiad-<env>` must exist. On Production it must also hold `compose.prod.yaml`. A missing folder or file exits 2.

The steps run in this order. A step runs only when the steps before it passed:

| Summary key | Command | Notes |
|---|---|---|
| `pull` | `docker compose pull` | Pulls the `<sha>` tags |
| `migrate` | `docker compose run --rm migrate` | Runs `alembic upgrade head`. See section 7 |
| `up` | `docker compose up -d` | Starts the services |
| `health` | `wget http://127.0.0.1:8080/health` inside `web` | 30 tries, 2 seconds apart |
| `images` | Reads the digests of `web` and `api` | Used by the Staging digest check |
| `eval` | `aiad eval --cases <n>` in `api` | `n` is `EVAL_SMOKE_CASES` from `.env`. `0` or no line means all cases. Production skips this step |

Staging also runs the management set for each live tenant (`deploy.sh`).
After the steps, the script adds two best-effort blocks on Dev and Staging, `data` and `worker`. A failure in them does not change `status`.

Summary: one JSON line on stdout with the keys `env`, `sha`, `pull`, `migrate`, `up`, `health`, `eval`, `images`, `data`, `worker` and `status` (`deploy.sh`). `deploy/README.md` lists only the first nine keys. The script also prints `data` and `worker`.

Exit codes:
- `0`: all steps passed. `status` is `ok`.
- `1`: a step failed. `status` is `failed`. Later steps show `skipped`.
- `2`: rejected input, rejected user or missing stack folder. No JSON line is printed.

The script does not roll back. When `health` or `eval` fails, the new containers stay running.

## 4. Staging flow (when the stack exists)

This section describes what `promote-staging.yml` does. The flow does not run today.

1. The `plan` job reads the SHA of `main`. It runs on a schedule (05:00 UTC, Monday to Friday) or by a manual run.
2. The `plan` job skips the deploy when `main` has no `frontend/Dockerfile` or no `backend/Dockerfile`.
3. The `plan` job skips the deploy when an earlier run of this workflow deployed the same SHA and succeeded. The check reads the artifact `digests-<sha>`. A manual run with `rebuild: true` deploys again.
4. The `plan` job runs only when the run ref is `refs/heads/development`. A schedule run uses the default branch. Check the default branch of the repository.
5. The `build` job builds from the `main` SHA. It does not use the build cache. It pushes two tags: `<sha>` and `staging`. It writes `digests.json`.
6. The `scan` job works as in Dev.
7. The `deploy` job runs in environment `staging`. It runs `ssh deploy-staging@<host> "deploy <sha>"`.
8. The `deploy` job compares the running digests with `digests.json`. A mismatch fails the run (ADR-014).

## 5. Production flow (cannot deploy yet)

`deploy-prod.yml` is the real, guarded workflow (AIAD-214). It cannot deploy on 2026-12-15, because these are missing:
- An approved Gate 4 (`project/decisions/gate-4.md` on `main`).
- The Production secrets in GitHub. AIAD-99 must be `done` before anybody adds one (ADR-014, amendment 2026-12-15; AIAD-216).
- A Production stack, and a Staging stack with a deploy record.

Only the Tech Lead starts this workflow. Agents never start it. GitHub enforces no reviewer on the `production` environment (ADR-010), so the actor check is the control.

What the workflow does after a manual start from `main` with the input `sha`:

1. The `guard` job fails unless the actor and the triggering actor are `orges-ci`, the ref is `main`, and the input is a full 40-character SHA.
2. It fails unless Gate 4 has `status: approved` and a name in `decided_by`, and the SHA is on `main`.
3. It fails unless the newest Staging deploy record of the SHA succeeded and Staging runs this SHA now. It takes the image digests from that record.
4. The `deploy` job does the actor, Gate 4 and Staging checks again.
5. It runs `ssh deploy-prod@<host> "deploy <sha> <web digest> <api digest>"`. The images come by digest, never by tag (`deploy/compose.prod.yaml`).
6. It compares the running digests with the record and calls `/health` on the public URL.

After a failure, use "Re-run all jobs". Do not re-run the `deploy` job alone.

Production runs no evaluation and gives no `data` and no `worker` block, so that no tenant data reaches the workflow log.

## 6. Rollback to a previous SHA

Status: no workflow does a rollback, and nobody has tested the steps below on the VM. They follow from `deploy.sh` and `compose.yaml`. Only Dev has a stack today. Test them on Dev before you need them.

The Tech Lead decides on a rollback. IT Operations runs it on the VM. First choice: revert the change on `development` and let the normal deploy run.

Before you start:
1. Find the SHA of the last good deploy in the summary of the older `deploy-dev` run (`sha`, with `status` `ok`).
2. Make sure that the images `web:<sha>` and `api:<sha>` are in the registry. They exist only when the build of that SHA ran.
3. Compare `backend/migrations/versions/` of the two SHAs. Use the matching case below.

Case A, no new migration between the two SHAs. Run the deploy script for the older SHA as the deploy user:

```
sudo -u deploy-dev env SSH_ORIGINAL_COMMAND="deploy <sha>" /usr/local/bin/aiad-deploy
```

Case B, the newer SHA added a migration. Case A fails at `migrate`: the older image does not contain the new revision, and Alembic stops with `Can't locate revision identified by`. The running containers do not change. Skip `migrate` and start the older images on the new schema:

```
cd /opt/stacks/aiad-dev
sudo -u deploy-dev env IMAGE_TAG=<sha> docker compose pull
sudo -u deploy-dev env IMAGE_TAG=<sha> docker compose up -d
sudo -u deploy-dev env IMAGE_TAG=<sha> docker compose exec -T web wget -q -O /dev/null http://127.0.0.1:8080/health && echo healthy
```

The `api` service needs some time to start. If the last command does not print `healthy`, run it again every few seconds for about 60 seconds. `deploy.sh` waits in the same way. Only after that time does the rollback count as failed.

Case B works only when the older code runs on the new schema. The architecture asks for this (expand and contract, section 11), but no check proves it. Read each new migration first. Do not run a downgrade: it can delete data.

After a rollback:
- The next deploy of `development` puts the newer version back. Revert or fix the cause first.
- Do not use "Re-run failed jobs" to roll back. It reuses an old gate result and can put an older SHA on Dev by accident. See `../runbook.md`, "Dev deploy order".

Staging: `promote-staging.yml` always takes the tip of `main`. It has no input for an older SHA. Production: `deploy-prod.yml` deploys only the SHA that Staging runs now, so it cannot deploy an older SHA by itself. No tested Production rollback exists. Agree on one before Gate 4.

## 7. Migrations

- The `migrate` service runs `alembic upgrade head` (`deploy/compose.yaml`).
- The `migrate` service uses role `aiad_owner`. It is the only application service with `AIAD_OWNER_DB_PASSWORD`. The `db` service also has it, for the init script, the backup and the restore test. Do not remove it there.
- `deploy.sh` runs `migrate` once per deploy. It runs before `up`. When `migrate` fails, `up` does not run. The old containers keep running.
- `backend/migrations/env.py` runs all pending migrations in one transaction. A failure rolls back the run, unless a migration commits by itself.
- To read the head revision, run `cd backend && uv run alembic heads`. It must show one head.
- A database made before AIAD-114 needs `01-roles.sh` run once as the superuser. A database made before AIAD-118 needs it again or the `vector` extension. See `deploy/README.md`, steps 7 and 8. Without these steps `migrate` fails on purpose.
- Every migration file has a `downgrade()` function. No script runs a downgrade. Some downgrades drop tables. For example, `0055` drops `app.alert_log`, and `0057` drops `app.risk_threshold` and its view. Do not use a downgrade as a rollback step.
- `docs/architecture.md`, section 11, says migrations are expand-and-contract. No code checks this rule. A reviewer checks each migration by hand.

## 8. Secrets and rotation at handover

Rules (ADR-009):
- App secrets live in `/opt/stacks/aiad-<env>/.env` on the VM. The file mode is `600`. Each environment has its own values.
- Source credentials that Admins enter are stored encrypted in the database.
- Deploy keys and host settings for GitHub Actions are repository secrets.
- Rotate at handover, after a suspected leak, and when a person with access leaves.
- No secret goes in code, the Compose file, an image, a log or a prompt.

Owners:
- IT Operations owns the `.env` files and the host backup settings (ADR-009; `backup-restore.md`).
- The Tech Lead owns the GitHub repository secrets, the Notion integration and the apps at Asana, Atlassian and HubSpot (ADR-009; ADR-010).
- The repository names no persons. Write the names in `docs/handover.md` at handover.

| Name | Where it lives | Used by | Who rotates | Effect of a change |
|---|---|---|---|---|
| `POSTGRES_PASSWORD` | Stack `.env` | `db` | IT Operations | The `db` container reads it at the first start of an empty volume. A change does not change the existing superuser password. See "Database passwords" below. |
| `AIAD_OWNER_DB_PASSWORD` | Stack `.env` | `db` (init), `migrate`, `db` (backup) | IT Operations | `01-roles.sh` creates the role only when it does not exist. No migration sets a password. A `.env` change alone does not change the role password. See "Database passwords" below. |
| `AIAD_APP_DB_PASSWORD` | Stack `.env` | `db` (init), `api`, `worker` | IT Operations | Same as above. A mismatch stops `api` or `worker` from connecting. |
| `AIAD_WORKER_DB_PASSWORD` | Stack `.env` | `db` (init), `api`, `worker` | IT Operations | Same as above. |
| `ENTRA_CLIENT_SECRET` | Stack `.env` | `api` | IT Operations, with the Entra app owner | Change it in Entra and in `.env`. Recreate `api`. |
| `SESSION_SECRET` | Stack `.env` | `api` | IT Operations | Signs the login-flow cookie and the CSRF tokens (`config.py`). Logins in progress fail. Signed-in users keep their session, and the app gets a new CSRF token by itself. Recreate `api`. |
| `CREDENTIALS_ENCRYPTION_KEY` | Stack `.env` | `api`, `worker` | IT Operations | Encrypts the stored source credentials and the webhook secrets (AES-256-GCM, ADR-009). No re-encryption code exists in the repository. A new key makes both unreadable. Do not change it without a re-encryption plan. Open item. |
| `NOTION_OAUTH_CLIENT_SECRET` | Stack `.env` | `api`, `worker` | Tech Lead (integration), IT Operations (`.env`) | ADR-009, item 8: make a new secret in Notion. Update `.env` in every environment. Recreate `api` and `worker`. |
| `ASANA_OAUTH_CLIENT_SECRET`, `JIRA_OAUTH_CLIENT_SECRET`, `HUBSPOT_OAUTH_CLIENT_SECRET` | Stack `.env` | `api`, `worker` | Tech Lead (app at the provider), IT Operations (`.env`) | Empty until IT Operations adds the values. The apps at Asana and Atlassian are registered; the HubSpot app is not (`../runbook.md`, "Sign-in connections"). To rotate: make a new secret in the app of the provider. Update `.env` in every environment. Recreate `api` and `worker`. Not tested with a registered app. |
| `OPENAI_API_KEY`, `AZURE_OPENAI_API_KEY` | Stack `.env` | `api`, `worker` | IT Operations | Recreate `api` and `worker`. |
| Webhook secret of a tenant and source | Database, encrypted with `CREDENTIALS_ENCRYPTION_KEY` | `api` | IT Operations, with the Admin of the source | Run `aiad webhook-secret set <tenant> <jira\|hubspot>` as in `deploy/README.md`, "Webhooks". Change the secret in the source at the same time. Until both match, webhooks get 401 and the hourly sync still runs. |
| `SMTP_PASSWORD` | Stack `.env` | `worker` | IT Operations | Recreate `worker`. |
| `BACKUP_ACCESS_KEY_ID`, `BACKUP_SECRET_ACCESS_KEY` | `/etc/aiad-backup.env` on the host | `backup.sh`, `restore.sh` | IT Operations | The next cron run reads the new values. The key needs read, list, write and delete on the backup prefix only: `backup.sh` lists and deletes, and `restore.sh` reads. |
| `BACKUP_ENCRYPTION_KEY` (age public key) | `/etc/aiad-backup.env` on the host | `backup.sh` | IT Operations | Public key. New backups use the new key. Keep the old private key until the last backup made with the old key leaves retention (about 10 weeks). |
| age private key | Offline, with IT Operations | `restore.sh` only (`BACKUP_IDENTITY_FILE`) | IT Operations | Never on the VM, except for a restore test. Delete the copy after the test. |
| `AIAD_DEPLOY_KEY_DEV`, `AIAD_DEPLOY_KEY_STAGING` | GitHub repository secrets | `deploy-dev.yml`, `promote-staging.yml` | Tech Lead, with IT Operations (the public key on the VM) | Replace the key on the VM and the secret together. No procedure in the repository. |
| `AIAD_HOST`, `AIAD_KNOWN_HOSTS` | GitHub repository secrets | Deploy workflows | Tech Lead | A new host key needs a new `AIAD_KNOWN_HOSTS`. The SSH check is strict. |
| `AIAD_DEPLOY_KEY_PROD`, `AIAD_PROD_HOST`, `AIAD_PROD_KNOWN_HOSTS`, `AIAD_PROD_URL` | GitHub, not created yet | `deploy-prod.yml` | Tech Lead | AIAD-99 must be `done` before anybody adds one of them (ADR-014, amendment 2026-12-15). |

Names not in this table are out of scope for this runbook.

A deploy does not copy `deploy/compose.yaml` to the VM. It only pulls the images and runs `docker compose up -d`. When a commit changes `deploy/compose.yaml`, IT Operations copies the new file to the stack folder before the next deploy. A setting that the file on the VM does not name does not reach a container, also when `.env` has it. On 2026-12-17, the file on Dev was behind the repository.

How to apply a change in `.env`: run `docker compose up -d <service>` with the deployed SHA, as the deploy user (`README.md`, "How to run a `docker compose` command on the VM"). This creates the container again with the new values. `docker compose restart` does not read `.env` again, so the old value stays active.

Database passwords: the repository has no tested procedure. A new password needs two changes at the same time: the role in PostgreSQL (`\password <role>` in `psql` as the superuser, which keeps the value out of the shell history) and the `.env` value. Then recreate `db`, `api` and `worker`. Test it on Dev first. Open item.

Webhooks: `WEBHOOKS_ENABLED` in `.env` switches the route on. Dev keeps it `false`. `compose.yaml` also passes `WEBHOOK_SECRET_JIRA` and `WEBHOOK_SECRET_HUBSPOT` from `.env`, but no code reads them. A change of these two values has no effect. The secrets in use are the ones in the database (table above).

## 9. CI checks for deploy files

`ci.yml` checks the compose file (`check-compose.mjs`, REQ-084), the deploy pytest suite, `shellcheck` and `actionlint`. `actionlint` runs on `ci.yml` and the three deploy workflows. CI also checks that each Production image has a digest.
