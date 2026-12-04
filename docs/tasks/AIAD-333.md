# AIAD-333: Load the settings of owner-role CLI commands and the worker outside dev: check the app DB password and the session secret where they are used

**Requirement IDs:** REQ-062, REQ-068, REQ-070, REQ-013, REQ-058, REQ-066 · **Labels:** backend, devops · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — It changes the secret checks that protect Staging and Production at startup (production config).
**Depends on:** none
**Branch:** `fix/AIAD-333-staging-settings-checks` off `development`
**ADRs:** ADR-010 (hosting and deploy), ADR-014 (merge rules)
**Origin:** Bug found by the Orchestrator on 2026-12-04 after AIAD-315 (PR #211). Rank 2095: before the UI tasks of `docs/plan.md` §13, because it breaks parts of every Staging deploy.

## Goal
On Staging and Production (`AIAD_ENV` is not `dev`), `aiad data-status`, `aiad seed-dashboards`, `aiad moco-areas`, `aiad tenant-groups` and the worker start without `AIAD_APP_DB_PASSWORD` and `SESSION_SECRET`, because they do not use them. The API still refuses to start outside dev when either value is empty.

## Context
- **The bug (checked in the code on `development`, 2026-12-04).**
  - `backend/src/aiad/config.py:98-104`: the model validator `Settings._require_db_password_outside_dev` raises when `AIAD_ENV` is not `dev` and `AIAD_APP_DB_PASSWORD` or `SESSION_SECRET` is empty. It runs at every `Settings` load, so every `get_settings()` call fails.
  - `deploy/compose.yaml`, service `migrate` (line 161): its `environment` has the `*database` block and `AIAD_OWNER_DB_PASSWORD` only. Service `worker` (line 98): `*database`, `*ai`, `AIAD_WORKER_DB_PASSWORD` and `CREDENTIALS_ENCRYPTION_KEY` only. Neither gets `AIAD_APP_DB_PASSWORD` or `SESSION_SECRET`. `Settings` has no `env_file` (`config.py:18`), so the VM `.env` reaches a container only through these lists.
  - `backend/src/aiad/cli.py`: `_data_status` (line 160), `_seed_dashboards` (146), `_moco_areas` (121) and the other owner commands call `get_settings().owner_database_url()`. `backend/README.md:38` runs `aiad tenant-groups set` through `migrate` too. On Staging each of these fails at `get_settings()` before it uses the owner URL.
  - `backend/src/aiad/worker.py:70` calls `get_settings()` at start. By the code, the worker exits at start on Staging and Production and restarts (`restart: unless-stopped`). Nobody has seen this yet, because Dev runs with `AIAD_ENV=dev`. Confirm it on Staging with `docker compose ps worker` (state and restart count) or in the `worker` block of the next Staging deploy summary.
  - `alembic upgrade head` (the `migrate` step) is **not** affected: `backend/migrations/env.py` reads the environment directly and does not load `Settings`.
- **Effect on the deploy (from `deploy/deploy.sh` on `development`).** The deploy does **not** fail; it degrades. The probe `docker compose run --rm -T migrate aiad data-status --help` (line 119) succeeds, because `--help` exits before the command loads settings. Then `collect_data` (line 93) runs `aiad data-status`, which exits non-zero; `out=$(...) || return 1` keeps `set -e` from ending the script, line 120 prints `deploy: data status unavailable` to stderr, and `data` stays `null` (line 89). The comment at lines 87-88 says both blocks never change the deploy status, and `deploy/tests/test_deploy.py::test_req_058_missing_or_failing_data_status_gives_null_and_keeps_ok` proves that. So Staging gets `"data": null` and `"status": "ok"`, and the worker problem shows only in the `worker` block (state and restarts). AIAD-315 is not on `main` yet, so the `data` block reaches Staging only after the next release or Staging deploy that holds #211.
- **Existing pattern to follow.** `Settings.owner_database_url()` (line 126) and `worker_database_url()` (line 131) check their own password only when they are called. `create_app` (`backend/src/aiad/main.py:51-52`) checks `CREDENTIALS_ENCRYPTION_KEY` at API start. Users of `database_url()` (app role): `main.py:55`, `main.py:60`, `agent/compose.py:69`, `cli.py:205` (eval, runs in the `api` container, which has the password).
- **Existing tests to change.** `backend/tests/test_health.py:145-170` (`test_empty_db_password_is_rejected_outside_dev`, `test_empty_db_password_is_allowed_in_dev_and_set_password_in_production`, `test_empty_session_secret_is_rejected_outside_dev`) expect the error at `Settings` load. `backend/tests/tenancy/test_context.py:163` builds a Staging `Settings` with both values. CLI tests: `backend/tests/ops/test_cli.py`, `backend/tests/ops/test_data_status.py`. Config tests: `backend/tests/test_config.py`.
- **Related item AIAD-329** (backlog, S, risk:high): validates the `data-status` output as JSON in `deploy/deploy.sh`. It has the same symptom area (the `data` block) but another cause and other files (`deploy/deploy.sh`, `deploy/tests/test_deploy.py`). Keep the two tasks apart: this fix needs no change in `deploy/`, and AIAD-329 needs no change in the backend. AIAD-329 can follow this task in any order.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`), `deploy/` (Compose, VM scripts).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Requirement text: `docs/requirements.md` (`### REQ-062`, `### REQ-068`, `### REQ-070`).

## Design (decided)
1. `config.py`: remove the model validator `_require_db_password_outside_dev`. Move the app password check into `database_url()`, with the same message "AIAD_APP_DB_PASSWORD must be set when AIAD_ENV is not dev" (like `owner_database_url()`).
2. `main.py` `create_app`: next to the `CREDENTIALS_ENCRYPTION_KEY` check, raise "SESSION_SECRET must be set when AIAD_ENV is not dev" when `aiad_env != "dev"` and the session secret is empty. `create_app` already calls `database_url()`, so the API still fails fast at start on both values.
3. No change in `deploy/compose.yaml`: do **not** give `migrate` or `worker` the app password or the session secret (least privilege, REQ-070). No change in `deploy/deploy.sh` or `scripts/`.
4. Update the module docstring or comments where they say that every `Settings` load needs these values.

Rejected option: add `AIAD_APP_DB_PASSWORD` and `SESSION_SECRET` to the `migrate` and `worker` environments. It is two lines, but it hands secrets to containers that never use them, and it touches `deploy/` (an always-check path).

## Constraints
- No secret in code, tests or logs (REQ-070). The error messages name the variable, never a value.
- The API must still refuse to start outside dev with an empty app password, an empty session secret or an empty credentials key; `/health` behaviour is unchanged (REQ-062).
- One PR into `development`, Conventional Commits (`fix(backend): …`), under 400 changed lines (expected below 120).
- If the fix turns out to need a change in `scripts/` (Tech Lead merge path) or `deploy/` (always-check path), stop and tell the Orchestrator first.

## Out of scope
- JSON validation of the `data-status` output in `deploy.sh` (AIAD-329).
- New Staging secrets or `.env` changes on the VM.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given `AIAD_ENV=staging` and only the `migrate` variables (`*database` block and `AIAD_OWNER_DB_PASSWORD`), when `get_settings()` runs and `owner_database_url()` is read, then no error is raised (unit test in `backend/tests/test_config.py`, REQ-070).
- [ ] Given the same environment, when `aiad data-status` runs against the test database through the CLI entry point (`backend/tests/ops/test_cli.py` pattern, `monkeypatch.setenv`), then it exits 0 and prints one JSON line (REQ-013, REQ-058).
- [ ] Given `AIAD_ENV=staging` and only the `worker` variables (`*database`, `AIAD_WORKER_DB_PASSWORD`, a valid `CREDENTIALS_ENCRYPTION_KEY`), when `get_settings()` and `worker_database_url()` run, then no error is raised (REQ-066).
- [ ] Given `AIAD_ENV` `staging` or `production` and an empty app password, when `create_app(settings)` runs, then it raises with "AIAD_APP_DB_PASSWORD" (REQ-062); with an empty session secret, it raises with "SESSION_SECRET" (REQ-068); with both set, it starts. Given `dev`, empty values still pass.
- [ ] Given `settings.database_url()` with `AIAD_ENV=staging` and an empty app password, then it raises with "AIAD_APP_DB_PASSWORD".
- [ ] The existing tests in `backend/tests/test_health.py:145-170` move from `Settings` load to `create_app` / `database_url()`; no test is deleted without a replacement.
- [ ] `deploy/tests/test_deploy.py` stays green (no change expected).
- [ ] After the merge and the next Staging deploy, the Orchestrator checks the Staging deploy summary: `data` is not `null` and the `worker` block shows `running` with a stable restart count. Record the result as a comment on the item.
- [ ] Tests: pytest; names contain the requirement ID (`req062`, `req068`, `req070`, `req058`) and carry `@pytest.mark.req(...)`. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest tests/test_config.py tests/test_health.py tests/ops tests/tenancy/test_context.py -q && cd ../deploy && uvx --from pytest==8.4.2 pytest -q tests`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-333 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
