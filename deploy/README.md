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
8. A database that was created before AIAD-118 needs one more step before the first deploy that runs migration 0004. IT Operations runs `01-roles.sh` again as the superuser (it is safe to repeat). Alternatively, run `CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;` as the superuser. Without the pgvector extension, `migrate` fails on purpose.

`IMAGE_TAG` is a 40-hex commit SHA set by the deploy script. The file fails when it is unset. The value in `.env.example` is a placeholder.

## Webhooks (Staging and Production only, REQ-014)

Dev keeps `WEBHOOKS_ENABLED=false`: the path answers 404. To switch webhooks on for Staging:

1. Set `WEBHOOKS_ENABLED=true` and `AIAD_PUBLIC_URL` (the public https URL, which HubSpot signs; the `Host` header is never used; HubSpot also signs a query string, which the route adds to the URI). `WEBHOOKS_ENABLED=true` is refused when `AIAD_ENV=dev`. `CREDENTIALS_ENCRYPTION_KEY` must be set.
2. Staging is otherwise office and VPN only (architecture section 14 item 22). Add a per-path allow for `/api/webhooks/` in the `vhost.d` file of the Staging host, so that only this path is public. The proxy file lives on the VM, not in this repository. Example for nginx-proxy: in `vhost.d/<host>_location` put a `location /api/webhooks/ { allow all; proxy_pass ...; }` block next to the existing network `allow`/`deny` lines. Do not widen any other path. The API checks the signature, so a call without a valid one gets 401.
3. Set the secret of each tenant and source with the owner CLI. The secret is read from stdin and is never an argument: `printf '%s
' "$SECRET" | docker compose run --rm -T -e CREDENTIALS_ENCRYPTION_KEY migrate aiad webhook-secret set <tenant> jira`, or `aiad webhook-secret set <tenant> jira --generate` to make a new one (shown once). The `migrate` container holds the owner role but not the encryption key, so `-e CREDENTIALS_ENCRYPTION_KEY` passes it from the shell of IT Operations for this one run (set it from the `.env` value without printing it). The command prints the path `/api/webhooks/<source>/<tenantKey>`. Enter that URL and the secret in Jira or HubSpot. HubSpot uses the client secret of the app as the signing secret.
4. Replay entries live 24 hours; the daily retention job purges them.

## Checks

```
docker compose --env-file deploy/.env.example -f deploy/compose.yaml config -q
```

Networks: `app` (web, api) and `internal` (api, worker, db, migrate) are `internal: true`. `egress` is for api and worker. No service publishes a port.
Run migrations once per deploy: `docker compose run --rm migrate`.

## Deploy script (`deploy.sh`)

IT Operations installs it root-owned (`root:root`, mode `755`) as `/usr/local/bin/aiad-deploy`. It is the forced command of the `deploy-dev` and `deploy-staging` SSH keys (`command="/usr/local/bin/aiad-deploy",restrict`).

- Input: `deploy <40-hex SHA>` in `$SSH_ORIGINAL_COMMAND`. Any other input, or any other user, exits 2 before the first docker command.
- Production (user `deploy-prod`, AIAD-214) accepts only `deploy <40-hex SHA> <web digest> <api digest>`; a digest is `sha256:` and 64 hex characters. Any other form exits 2 before the first docker command. The script exports `AIAD_WEB_DIGEST`, `AIAD_API_DIGEST` and `COMPOSE_FILE=compose.yaml:compose.prod.yaml`. IT Operations copies `compose.prod.yaml` next to `compose.yaml` in `/opt/stacks/aiad-prod/`. Compose then pulls `web@<digest>` and `api@<digest>` (also for `worker` and `migrate`); no image uses a tag.
- Production runs no evaluation and collects no `data` or `worker` block (`null` in the summary), so no tenant data reaches the public workflow log. AIAD-216 decides on a Production evaluation.
- The Production workflow checks the actor, Gate 4, the SHA and the Staging record before it deploys. After a failure, use "Re-run all jobs", not "Re-run failed jobs" on the `deploy` job alone. Only `orges-ci` can re-run it; the `deploy` job checks the actor, Gate 4 and the Staging record again.
- The user name selects the environment and the stack folder `/opt/stacks/aiad-<env>`.
- Steps: `docker compose pull`, `docker compose run --rm migrate`, `docker compose up -d`, a health check of `GET /health` inside `web` (30 tries, 2 s apart), the evaluation run, the image digests.
- On Dev and Staging, the evaluation run (`aiad eval --cases <n>`) always follows the health check. It reads `EVAL_SMOKE_CASES` from `.env` (`0` or unset means the full set). A non-zero exit, a failed `exec` or a `WARNING: no evaluation cases found` line fails the step (`"eval":"failed"`) and the deploy. On Staging only, the script then lists the keys of the live tenants with `docker compose run --rm -T migrate aiad tenants live-keys` (the owner role is only in `migrate`) and runs `aiad eval --set management --tenant <key>` in the `api` service for each key (the full set, AIAD-213). No live tenant, a key list that fails, a tenant without cases or a failed run fails the step; the same rules apply. On Dev and Staging, the summary has `"eval":"skipped"` only when an earlier step failed. On Production it is always `skipped`.
- Stdout is one JSON line: `{"env","sha","pull","migrate","up","health","eval","images","status"}`. Docker output goes to stderr. The script never prints `.env` values.
- Exit codes: `0` ok, `1` a step failed (`"status":"failed"`, later steps `skipped`), `2` rejected input or user, or a missing stack folder (no JSON line).
- `AIAD_STACKS_ROOT`, `AIAD_HEALTH_TRIES` and `AIAD_HEALTH_DELAY` exist for the tests. Do not set them for the SSH user.
- Do not add `AIAD_*` to `AcceptEnv` in `sshd_config`, and keep `PermitUserEnvironment no`. Then an SSH client cannot set these variables.
- The `web` image proxies `/health` and `/api/` to `api` (AIAD-113), so the health check passes once `api` and the database are up.
- `web` limits `/health` for outside traffic to 10 requests per second (burst 20) in one shared bucket, because each probe opens a database connection. Checks from inside `web` (127.0.0.1) are not limited. An outside uptime check can get 429 while someone floods the probes: 429 means throttled, not down. Do not alert on a single 429.

Tests (stub `docker`): `cd deploy && python -m pytest -q tests`
