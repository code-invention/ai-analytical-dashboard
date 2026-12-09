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

The host needs `age`, the AWS CLI (`aws`), and a working `mail` command. The `age` private key stays offline with IT Operations. It never goes on the VM that runs the backup.

## Nightly backup

`deploy/backup.sh` runs from the Production stack folder (`AIAD_STACK_DIR`, default `/opt/stacks/aiad-prod`). Example cron line:

```
30 1 * * * . /etc/aiad-backup.env && /opt/stacks/aiad-prod/backup.sh >> /var/log/aiad-backup.log 2>&1
```

1. It dumps the database with `pg_dump -Fc` as `aiad_owner` and archives the uploads volume.
2. It pipes both streams through `age`. No plain dump or archive reaches the disk.
3. It copies `aiad-<YYYYMMDD>-db.dump.age` and `aiad-<YYYYMMDD>-uploads.tar.age` to the target.
4. Retention keeps the newest 14 dates and the newest 8 Sunday dates. It deletes the other files.
5. On any failure the script exits non-zero and sends one mail to `BACKUP_ALERT_EMAIL`. The mail names the failed step only.

## Restore test (go-live, then monthly)

Run at night. Dev must be stopped: the script refuses to run while the `aiad-dev` project has containers.

```
BACKUP_IDENTITY_FILE=/path/to/age-identity.txt ./restore.sh 20261208
```

1. The script downloads and decrypts the backup of that date.
2. It starts a temporary Compose project `aiad-restore` with its own database volume and a memory limit (`RESTORE_MEMORY`, default `1536m`).
3. It restores the dump, counts the restored tables, and lists the uploads archive.
4. It prints one JSON line with `backup`, `tables`, `uploadFiles` and `durationSeconds`. Record that line and the backup age in the monthly restore record.
5. It always deletes the project and its volumes at the end.

The restore passes REQ-074 when the backup is at most 24 hours old and `durationSeconds` is inside one business day.

## Common failures

| Symptom | Cause | Action |
|---|---|---|
| Mail says step `dump` or `uploads` | A container is down, or `aiad_owner` cannot connect | Check `docker compose ps`, then the db log |
| Mail says step `upload` | Target or key is wrong, or the network is down | Check `BACKUP_*` and run `aws s3 ls` with the same values |
| Mail says step `retention` | The delete right is missing | Fix the key policy. The new backup is already stored |
| No mail and no backup | Cron did not run | Check the cron log and the host `mail` setup |
| `restore.sh` exits 3 | Dev is running | Stop Dev, then run again |
