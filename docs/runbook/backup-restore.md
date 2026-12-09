# Backup and restore (AIAD-215)

Scope: Production only. Dev and Staging have no database backups (REQ-061).
Targets: RPO 24 hours, RTO 1 business day (REQ-074).

## Host settings (IT Operations)

Set these on the host, for the cron user. Never put them in the app `.env` or in the repository.

| Name | Meaning |
|---|---|
| `BACKUP_TARGET_URL` | Off-site bucket and prefix in the EU, for example `s3://bucket/aiad` |
| `BACKUP_ACCESS_KEY_ID`, `BACKUP_SECRET_ACCESS_KEY` | Write and delete rights on that prefix only |
| `BACKUP_ENCRYPTION_KEY` | The `age` recipient (public key) |
| `BACKUP_ALERT_EMAIL` | The IT Operations address for failure mail |
| `BACKUP_ENDPOINT_URL` | Optional, for an S3-compatible store |

Keep them in `/etc/aiad-backup.env`: mode `600`, owner the cron user.

The host needs `age`, the AWS CLI (`aws`), and a working `mail` command. The `age` private key stays offline with IT Operations. It never goes on the VM that runs the backup.

## Install

Copy `deploy/backup.sh` and `deploy/restore.sh` to `/opt/stacks/aiad-prod/` (owner the cron user, mode `750`). Copy them again after each change in the repository.

Check the bucket region once at install and after every change of the target. It must be an EU region. Write the region in the install record.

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
3. It restores the dump (`pg_restore --no-comments`, because `COMMENT ON EXTENSION` needs a superuser), counts the restored tables, and lists the uploads archive. It fails when no table or no upload file is found.
4. It prints one JSON line with `backup`, `tables`, `uploadFiles` and `durationSeconds`. Record that line, the bucket region and the backup age (`backupAgeHours`) in the monthly restore record.
5. It always deletes the project and its volumes at the end.

The restore passes REQ-074 when the backup is at most 24 hours old and `durationSeconds` is inside one business day.

## Common failures

| Symptom | Cause | Action |
|---|---|---|
| Mail says step `dump` or `uploads` | A container is down, or `aiad_owner` cannot connect | Check `docker compose ps`, then the db log |
| Mail says step `upload` | Target or key is wrong, or the network is down | Check `BACKUP_*` and run `aws s3 ls` with the same values |
| Mail says step `retention` (listing or delete failed) | The delete right is missing | Fix the key policy. The new backup is already stored |
| No mail and no backup | Cron did not run | Check the cron log and the host `mail` setup |
| `restore.sh` says "cleanup FAILED" (exit 5, or the first error code) | `docker compose down -v` failed | Run `docker compose -p aiad-restore down -v` by hand and check `docker ps` |
| `restore.sh` exits 3 | Dev is running | Stop Dev, then run again |
