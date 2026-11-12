# Deploy files

`compose.yaml` serves Dev and Staging. Production adds `compose.prod.yaml` (AIAD-214).
Each environment is its own Compose project with its own database, volumes, networks and limits.

## IT Operations set-up (per environment)

1. Copy `compose.yaml` and `.env.example` to `/opt/stacks/aiad-<env>/` and rename the example to `.env` (owner: the deploy user, mode `600`).
2. Fill every row marked `# secret`. Each environment has its own values. Never commit a filled `.env`.
3. Set `COMPOSE_PROJECT_NAME` (`aiad-dev` or `aiad-staging`), `AIAD_ENV`, the URLs and `VIRTUAL_HOST`/`LETSENCRYPT_HOST`.
4. Set the limits. The defaults are the Dev and Staging starting values of `docs/architecture.md` section 7. Change `*_CPUS`, `*_MEMORY` and `DB_SHARED_BUFFERS` after the Sprint 1 backfill review.
5. Make sure the external network `edge` exists (the file calls it `proxy`).
6. Copy the folder `db-init/` next to `compose.yaml`. Postgres runs `01-roles.sh` on the first start of an empty volume. The script creates the roles and revokes EXECUTE on `set_config` and TEMPORARY on the database from PUBLIC.
7. A database that was created before AIAD-114 needs this step once. IT Operations runs the init script as the superuser: `docker compose exec db sh /docker-entrypoint-initdb.d/01-roles.sh`. The script creates the missing roles and revokes the PUBLIC privileges. Without it, `migrate` fails on purpose.

`IMAGE_TAG` is a 40-hex commit SHA set by the deploy script. The file fails when it is unset. The value in `.env.example` is a placeholder.

## Checks

```
docker compose --env-file deploy/.env.example -f deploy/compose.yaml config -q
```

Networks: `app` (web, api) and `internal` (api, worker, db, migrate) are `internal: true`. `egress` is for api and worker. No service publishes a port.
Run migrations once per deploy: `docker compose run --rm migrate`.
