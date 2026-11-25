# AIAD backend

## Logging

The API writes logs as JSON lines to stdout (REQ-070, REQ-077).

- `LOG_LEVEL` sets the minimum level. The default is `INFO`. Valid values are `CRITICAL`, `FATAL`, `ERROR`, `WARN`, `WARNING`, `INFO`, `DEBUG` and `NOTSET`. The check ignores case.
- An invalid `LOG_LEVEL` stops the start-up with a `ValueError` that names the setting.
- The uvicorn access log is muted. The request ID middleware replaces it.
- Every standard-library log line (uvicorn start-up lines, SQLAlchemy, third-party code) shows as `stdlib_log`. Their text is free text, and the filter does not keep free text. A structlog call with positional arguments (`log.info("%s", value)`) or an event name that fails the name check shows as `redacted_event`. One limit remains: a bare f-string that yields one lowercase token (for example `log.info(f"{name}")`) cannot be caught. Use fixed event names.
- Every response carries an `X-Request-ID` header. The API accepts a client value only if it matches `[A-Za-z0-9._-]{1,64}`. Otherwise it creates a new ID.
- To find the request ID of a failed request (HTTP 500), search the logs for the event `request_failed`. The line holds `request_id` and `error_type`. It holds no error text.
- Logs carry only these keys: `event`, `level`, `timestamp`, `request_id`, `tenant_id`, `user_id`, `status`, `duration_ms` and `error_type`. The filter drops every other key and every value that does not match the shape of its key. Do not add a key to the list if it can hold personal data.
  - `user_id` must be a UUID (the Entra object ID).
  - `tenant_id` must be a lowercase tenant key (no run of four digits) or a UUID.
  - `error_type` must be a class name: an optional lowercase module path, then a CapWords name, at most 64 characters (`ValueError`, `sqlalchemy.exc.OperationalError`). Names such as `jane.doe` fail.
  - `status` must be an integer from 100 to 599. A boolean fails.
  - `duration_ms` must be an integer or a float from 0 to 86 400 000 (24 hours). A boolean, `nan` and `inf` fail.
- Limits that remain:
  - A slug-shaped name (for example `tenant_id="jane-doe"`) passes until the code checks `tenant_id` against the list of known tenant keys. A lowercase account number with fewer than four digits in a row also passes.
  - A client can choose its `X-Request-ID` (any value that matches `[A-Za-z0-9._-]{1,64}`) until AIAD-243 makes nginx replace it with `$request_id`.
- `configure_logging` makes SQLAlchemy skip its own stdout handler for every logger name. This covers named engines (`logging_name`) and every pool class. SQLAlchemy lines go through the filter and show as `stdlib_log`. Keep `echo` and `echo_pool` off anyway: they raise the log volume. A test fails if a SQLAlchemy upgrade removes the private function that the code replaces.
- `RequestIdMiddleware` sends the plain 500 response itself when the app raises before the response starts. If someone adds `@app.exception_handler(Exception)`, move the 500 into that handler. Otherwise the middleware drops the handler's response.

## Entra group map

Only the `aiad_owner` database role can write `app.tenant_group_map`. On the VM, only the
`migrate` service holds `AIAD_OWNER_DB_PASSWORD`, so run the CLI through it.

The `migrate` service needs `IMAGE_TAG`. The deploy script sets it to the commit SHA that
is deployed. Set it by hand on each run. The placeholder in `.env` does not work. Without a
real tag, Compose tries to pull an image from ghcr.io and fails.

Run the command in the stack folder of the environment, for example `/opt/stacks/aiad-dev`:

```sh
cd /opt/stacks/aiad-dev
IMAGE_TAG=<deployed sha> docker compose run --rm migrate aiad tenant-groups set <tenant> <management|admin> <group-object-id>
```

- `<tenant>` is the tenant key, for example `code-invention`.
- `<group-object-id>` is the object ID of the Entra group. IT Operations gives it to the Tech Lead.

### Find the deployed SHA

Run this on the VM. Use `docker ps`, not `docker compose ps`: Compose also needs `IMAGE_TAG`
for that command. The Compose project of an environment is `aiad-<env>`, for example `aiad-dev`.

```sh
docker ps --filter label=com.docker.compose.project=aiad-dev   --filter label=com.docker.compose.service=api --format '{{.Image}}'
```

The output looks like `ghcr.io/code-invention/ai-analytical-dashboard/api:<40-hex sha>`.
Use the 40 hex characters after the last colon as `<deployed sha>`. The `web` and `worker`
containers use the same tag.

Roles apply at the next login of each user. A group that no longer maps a user to a tenant ends
that user's sessions in the tenant at the next login.
