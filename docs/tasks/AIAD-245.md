# AIAD-245: Close the remaining log redaction gaps from the PR #46 review

**Story:** AIAD-82 · **Requirement IDs:** REQ-070, REQ-077 · **Labels:** backend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — The log filter is the control that keeps personal data and secrets out of the logs. Only the Tech Lead merges the PR (ADR-014).
**Depends on:** AIAD-121
**Branch:** `fix/AIAD-245-log-redaction-gaps` off `development`
**ADRs:** ADR-008 (`project/decisions/adr-008-real-data-outside-production.md`), ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`)

## Goal
The log filter in `backend/src/aiad/logging.py` drops all personal data, also in edge cases. The fourth review of PR #46 (AIAD-121) found four minor gaps. The Tech Lead merged PR #46 (ec3a96f) and moved the gaps to this task. The README states the limits that remain.

## Context
- Files to change or add:
  - `backend/src/aiad/logging.py`
  - `backend/tests/test_logging.py`
  - `backend/README.md` (section `## Logging`)
- Current code (`backend/src/aiad/logging.py`):
  - `ALLOWED_FIELDS`: `event`, `level`, `timestamp`, `request_id`, `tenant_id`, `user_id`, `status`, `duration_ms`, `error_type`. `redact_to_allow_list` drops every other key, and every value that fails `_is_safe_value`.
  - `NUMERIC_FIELDS = {"status", "duration_ms"}`: today any finite `int` or `float` passes, so `status=2**70` passes.
  - `_STRING_FIELDS["error_type"] = r"[A-Za-z_][A-Za-z0-9_.]{0,63}"`: today `"jane.doe"` passes.
  - `configure_logging` adds a `NullHandler` to four fixed SQLAlchemy loggers (`_SQLALCHEMY_LOGGERS`: `sqlalchemy.engine.Engine` and three pool classes), so that SQLAlchemy does not add its own plain stdout handler when `echo` is on. An engine with `logging_name="probe"` logs as `sqlalchemy.engine.Engine.probe`. That name is not in the list, so SQLAlchemy adds its own handler and prints bound parameters raw. A pool such as `StaticPool` logs as `sqlalchemy.pool.impl.StaticPool`. That name is not in the list either. Pool loggers never carry bound parameters, but with `echo_pool="debug"` SQLAlchemy adds its own handler, and the pool prints plain non-JSON lines that bypass the filter.
  - `RequestIdMiddleware` sends the plain 500 itself when the app raises before the response starts.
- Existing test to follow: `test_sqlalchemy_echo_does_not_print_raw_parameters` in `backend/tests/test_logging.py` (uses `capsys`). Tests use the marker `@pytest.mark.req("REQ-070")` (declared in `backend/pyproject.toml`).
- Requirement text: `docs/requirements.md` (`### REQ-070`, `### REQ-077`). Design: `docs/architecture.md` §9, §10.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- SQLAlchemy fix: make it independent of logger names. Either make `sqlalchemy.log._add_default_handler` a no-op in `configure_logging`, or make every engine that the code creates use `hide_parameters=True`. `hide_parameters=True` alone does not fix the `echo_pool` case: the pool lines stay plain non-JSON. If you patch the private function, add a test that fails when a SQLAlchemy upgrade removes or renames it.
- `status` accepts only an `int` (not `bool`) from 100 to 599.
- `duration_ms` accepts only an `int` or `float` (not `bool`) from 0 to 86 400 000 (24 hours, longer than any request or job). Name the maximum as a constant.
- `error_type` accepts only the shape of a class name, at most 64 characters: `([a-z_][a-z0-9_]*\.)*[A-Z][A-Za-z0-9_]*`. Existing callers log `type(exc).__name__` (for example `ValueError`), which still passes.
- Keep the README in ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). Use invented values such as `jane.doe@example.com`. No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- No new runtime dependency.

## Out of scope
- A check of `tenant_id` against the list of known tenant keys (needs the tenant table at start-up; note it on the item).
- The nginx request ID (AIAD-243) and the worker request ID (AIAD-244).

## Done when
- [ ] Given an engine with `echo=True` and `logging_name="probe"`, when it runs a query with an email parameter, then the email is not on stdout or stderr.
- [ ] Given an engine with `echo_pool="debug"` and `poolclass=StaticPool`, when it runs a query, then every stdout line is JSON from the filter.
- [ ] Given `status=2**70`, when it is logged, then the value is dropped. `status=200` and `status=499` still pass; `status=True`, `99` and `600` are dropped.
- [ ] Given `duration_ms` below 0 or above the maximum, then the value is dropped.
- [ ] Given `error_type="jane.doe"`, when it is logged, then the value is dropped. `ValueError` and `sqlalchemy.exc.OperationalError` still pass.
- [ ] The README `## Logging` section states the remaining limits: a slug-shaped name (for example `tenant_id="jane-doe"`) passes until the code checks it against the list of known tenant keys; a client can choose its `X-Request-ID` (any value that matches `[A-Za-z0-9._-]{1,64}`) until AIAD-243 makes nginx replace it with `$request_id`. If AIAD-243 has merged when you write this, state instead that nginx sets the ID.
- [ ] The README states that the middleware sends the plain 500 itself. If someone adds `@app.exception_handler(Exception)`, the 500 must move into that handler, or the handler's response is dropped.
- [ ] Tests: every new test carries `@pytest.mark.req("REQ-070")` or `@pytest.mark.req("REQ-077")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/test_logging.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead merge on the code host (risk:high, ADR-014).
- [ ] Item AIAD-245 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
