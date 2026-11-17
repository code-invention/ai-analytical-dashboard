# AIAD backend

## Logging

The API writes logs as JSON lines to stdout (REQ-070, REQ-077).

- `LOG_LEVEL` sets the minimum level. The default is `INFO`. Valid values are `CRITICAL`, `FATAL`, `ERROR`, `WARN`, `WARNING`, `INFO`, `DEBUG` and `NOTSET`. The check ignores case.
- An invalid `LOG_LEVEL` stops the start-up with a `ValueError` that names the setting.
- The uvicorn access log is muted. The request ID middleware replaces it.
- Every standard-library log line (uvicorn start-up lines, SQLAlchemy, third-party code) shows as `stdlib_log`. Their text is free text, and the filter does not keep free text. A structlog event name that fails the name check shows as `redacted_event`.
- Every response carries an `X-Request-ID` header. The API accepts a client value only if it matches `[A-Za-z0-9._-]{1,64}`. Otherwise it creates a new ID.
- To find the request ID of a failed request (HTTP 500), search the logs for the event `request_failed`. The line holds `request_id` and `error_type`. It holds no error text.
- Logs carry only these keys: `event`, `level`, `timestamp`, `request_id`, `tenant_id`, `user_id`, `status`, `duration_ms` and `error_type`. The filter drops every other key and every value that is not a short token. Do not add a key to the list if it can hold personal data. The `user_id` value must be a UUID (the Entra object ID). The filter drops any other value.
