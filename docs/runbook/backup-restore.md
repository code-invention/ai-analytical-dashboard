# Backup and restore (AIAD-215)

Scope: Production only. Dev and Staging have no database backups (REQ-061).
Targets: RPO 24 hours, RTO 1 business day (REQ-074).

## Host settings (IT Operations)

Set these on the host, for the cron user. Never put them in the app `.env` or in the repository.

| Name | Meaning |
|---|---|
| `BACKUP_TARGET_URL` | Off-site bucket and prefix in the EU, for example `s3://bucket/aiad` |
| `BACKUP_ACCESS_KEY_ID`, `BACKUP_SECRET_ACCESS_KEY` | Read, list, write and delete rights on that prefix only |
| `BACKUP_ENCRYPTION_KEY` | The `age` recipient (public key) |
| `BACKUP_ALERT_EMAIL` | The IT Operations address for failure mail |
| `BACKUP_ENDPOINT_URL` | Optional, for an S3-compatible store |

Keep them in `/etc/aiad-backup.env`: mode `600`, owner the cron user.

The host needs `age`, the AWS CLI (`aws`), and a working `mail` command. The `age` private key stays offline with IT Operations. It never goes on the VM that runs the backup.

## Install

Copy `deploy/backup.sh` and `deploy/restore.sh` to `/opt/stacks/aiad-prod/` (owner the cron user, mode `750`). Copy them again after each change in the repository.

Check the bucket region once at install and after every change of the target. It must be an EU region. Write the region in the install record.

Run this command to read the region. When `BACKUP_ENDPOINT_URL` is set, add `--endpoint-url "$BACKUP_ENDPOINT_URL"`:

```
set -a; . /etc/aiad-backup.env; set +a
AWS_ACCESS_KEY_ID="$BACKUP_ACCESS_KEY_ID" AWS_SECRET_ACCESS_KEY="$BACKUP_SECRET_ACCESS_KEY" \
  aws s3api get-bucket-location --bucket <bucket>
```

The command needs the bucket permission `s3:GetBucketLocation`. The scripts do not need it. If the backup key does not have it, the owner of the bucket runs the command with their own access.

The values that count as EU:

- AWS: a `LocationConstraint` that starts with `eu-`. The old value `EU` means `eu-west-1` (Ireland), which is in the EU. A `null` value means `us-east-1`, which is not EU.
- Another S3 provider: only the EU region names in its own documentation.

The `eu-` prefix alone is not enough: `eu-west-2` (London) and `eu-central-2` (Zurich) start with `eu-` but are not in an EU member state. Check the region name against the EU member states before you record it.

## Nightly backup

`deploy/backup.sh` runs from the Production stack folder (`AIAD_STACK_DIR`, default `/opt/stacks/aiad-prod`). Example cron line:

```
30 1 * * * set -a; . /etc/aiad-backup.env; set +a; /opt/stacks/aiad-prod/backup.sh >> /var/log/aiad-backup.log 2>&1
```

1. It dumps the database with `pg_dump -Fc` as `aiad_owner` and archives the uploads volume.
2. It pipes both streams through `age`. No plain dump or archive reaches the disk.
3. It copies `aiad-<YYYYMMDD>-db.dump.age` and `aiad-<YYYYMMDD>-uploads.tar.age` to the target.
4. Retention keeps the newest 14 dates and the 8 newest Sunday dates that are older than those 14. That is about 10 weeks of history (architecture section 9). It deletes the other files. A failed listing or delete is a failure with an alert.
5. On any failure the script exits non-zero and sends one mail to `BACKUP_ALERT_EMAIL`. The mail names the failed step only.

## Restore test (go-live, then monthly)

Run at night. Dev must be stopped: the script refuses to run while the `aiad-dev` project has containers, and when it cannot check.

The script runs on the Production VM and needs the private key there for the test only. Copy the identity file to the VM (mode `600`, owner the cron user), run the test, and delete the file at once after the run (`shred -u` or `rm`). Never leave the private key on the VM.

```
set -a; . /etc/aiad-backup.env; set +a
BACKUP_IDENTITY_FILE=/path/to/age-identity.txt ./restore.sh 20261208
```

1. The script downloads and decrypts the backup of that date.
2. It starts a temporary Compose project `aiad-restore` with its own database volume and a memory limit (`RESTORE_MEMORY`, default `1536m`).
3. It restores the dump as `aiad_owner` with two `pg_restore` runs, counts the restored tables, and lists the uploads archive. It fails when no table or no upload file is found.
   - Run 1 restores the schemas and their grants. Run 2 restores everything else.
   - Two runs are needed because `pg_restore` applies grants last. The curated views belong to `aiad_curated_owner`. The owner change of a view needs the CREATE grant of that role on schema `curated`. In one run, the owner change comes before the grant and fails.
   - Every object keeps its owner, grant, default privilege and row-level security policy from the dump. Do not use `--no-owner`: a curated view that `aiad_owner` owns bypasses row-level security (BYPASSRLS) and shows the rows of all tenants.
   - The restore needs no superuser and no new credential. `aiad_owner` uses its password inside the `db` container. The password is not on a command line.
   - `--no-comments` stays, because `COMMENT ON EXTENSION` needs a superuser.
   - The plain dump exists only in `/tmp` of the temporary `db` container. The script deletes it with the project.
4. It prints one JSON line with `backup`, `tables`, `uploadFiles`, `backupAgeHours` and `durationSeconds`. Record that line and the bucket region in the monthly restore record.
5. It always deletes the project and its volumes at the end.

The restore passes REQ-074 when the backup is at most 24 hours old and `durationSeconds` is inside one business day.
The script does not check these two limits. IT Operations checks them by hand and records the result.
`durationSeconds` covers the download, the restore and the checks. It does not cover the start of the application.

## What this restore does not do

`restore.sh` is a test. It restores into the temporary project `aiad-restore` and always deletes it. It never changes the Production database or the uploads volume.

The repository has no script and no tested procedure that restores a backup into the live Production stack. This is an open item for REQ-074. IT Operations must not treat a passed restore test as a tested recovery.

The test reads `compose.yaml` and `.env` from the stack folder (`/opt/stacks/aiad-prod`). After the loss of the VM, IT Operations first needs its own backup of `.env`. `CREDENTIALS_ENCRYPTION_KEY` is in that file and is not in the dump. Without it, the stored source credentials and webhook secrets are unreadable.

## Dry run on a test machine (AIAD-444)

Run `bash deploy/tests/dry-restore.sh` on a Linux machine or WSL2 with Docker, the compose plugin, `age` and the AWS CLI. Never run it on the Dev or Production VM.

1. It starts a source stack (`aiad-dry-src`) on `pgvector/pgvector:pg16` with synthetic data, one uploaded file, and an S3 stub (`motoserver/moto`). It uses a throwaway `age` key pair.
2. It runs `backup.sh`, and it checks that both objects start with the `age-encryption.org/v1` header and that no plain dump stays on disk.
3. It runs `backup.sh` again with a missing bucket. It passes only when the script exits non-zero, names the step `upload`, and sends the alert mail (REQ-063).
4. It seeds two synthetic tenants, `dryrun` (tenant A) and `dryrunb` (tenant B).
5. It runs `restore.sh` and compares the table list and the row count of every table in `app`, `core` and `raw` with the source (REQ-061, REQ-074). It prints the restore JSON line.
6. It compares owners, grants, default privileges and row-level security policies of the schemas `agent`, `app`, `core`, `curated` and `raw` between the source and the restored database. Any difference fails the script.
7. It probes the tenant isolation on the restored database (REQ-066). As `aiad_app` with the settings of tenant A and the Management role, `curated.v_billable_ratio` must return rows of tenant A and no row of tenant B.
8. It runs a negative control in a rolled-back transaction: the view then belongs to `aiad_owner`, and the same query must return rows of tenant B. If it does not, the probe cannot fail, and the script fails.
9. It removes all containers, volumes and networks that it made, also after a failure.

Without a local `age` or `aws`, run the script inside a `docker:cli` container with the Docker socket mounted. Mount the repository at the same path that the Docker daemon sees, and install `bash`, `coreutils`, `age` and `aws-cli` with `apk add`. Set `IMAGE_TAG` to a built api image tag, `DRY_S3_BIND=0.0.0.0` and `DRY_S3_HOST=host.docker.internal`.

## Common failures

| Symptom | Cause | Action |
|---|---|---|
| Mail says step `dump` or `uploads` | A container is down, or `aiad_owner` cannot connect | Check `docker compose ps`, then the db log |
| Mail says step `upload` | Target or key is wrong, or the network is down | Check `BACKUP_*` and run `aws s3 ls` with the same values |
| Mail says step `retention` (listing or delete failed) | The delete right is missing | Fix the key policy. The new backup is already stored |
| No mail and no backup | Cron did not run | Check the cron log and the host `mail` setup |
| `restore.sh` says "cleanup FAILED" (exit 5, or the first error code) | `docker compose down -v` failed | Run `docker compose -p aiad-restore down -v` by hand and check `docker ps` |
| `restore.sh` exits 3 | Dev is running | Stop Dev, then run again |
