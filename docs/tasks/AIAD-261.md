# AIAD-261: Fix '# secret' placeholders: own-line markers in .env.example, CI-only e2e secrets, settings reject them

**Story:** AIAD-82 · **Requirement IDs:** REQ-070, REQ-068 · **Labels:** backend · **Estimate:** S · **Sprint:** 1 (Tech Lead request, 2026-11-25)
**Risk:** risk:high — production config, app secrets and the session signing secret (auth). Only the Tech Lead merges the PR (ADR-014).
**Depends on:** none. The PR also needs one Tech Lead commit on the same branch (Step 4) before the merge.
**Branch:** `fix/AIAD-261-env-secret-placeholders` off `development`
**ADRs:** ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
No app secret can have the value `# secret`. The app refuses to start when a secret starts with `#`. The CI e2e stack gets explicit CI-only secrets from `deploy/compose.e2e.yaml`, so it does not depend on what `deploy/.env.example` contains. The Tech Lead moves each `# secret` marker in `deploy/.env.example` to its own comment line.

## Context
- **The problem** (verified by the Orchestrator on 2026-11-25 with `docker compose config` on a throwaway env file):
  - In an env file, Compose reads `KEY=                   # secret` (only whitespace between `=` and `#`) as the literal value `# secret`.
  - `KEY=` gives an empty string. `KEY=x # note` gives `x`.
  - `deploy/.env.example` marks secret lines as `KEY=<spaces># secret` (for example `CREDENTIALS_ENCRYPTION_KEY`).
- **Consequences today:**
  - An operator who copies the file to the VM and leaves a secret blank gives the app `# secret`.
  - `SESSION_SECRET`: the check "must be set when AIAD_ENV is not dev" in `backend/src/aiad/config.py` passes, and the login-flow cookie and CSRF tokens are signed with a public string. This is the security risk (REQ-068).
  - Other secrets fail later with unclear errors (for example a DB login error, or "not valid base64" for `CREDENTIALS_ENCRYPTION_KEY`).
  - The CI job `e2e-stack` (`.github/workflows/ci.yml`) runs Compose with `--env-file deploy/.env.example`. It passes today only because the api gets `SESSION_SECRET=# secret`. PR #92 (AIAD-131) already worked around this for `CREDENTIALS_ENCRYPTION_KEY`: `deploy/compose.e2e.yaml` sets a fixed CI-only key of 32 zero bytes.
- **Agent deny rule:** agents cannot read or edit `deploy/.env.example`. Do not try to work around it: do not `cat`, `grep` or copy the file, and do not print the output of `docker compose ... --env-file deploy/.env.example config`. Running the stack with `--env-file deploy/.env.example` (the e2e command below) is allowed. Never widen the rule.
- **Files to change or add:**
  - `backend/src/aiad/config.py`: class `Settings`. Today the secrets are these `SecretStr` fields: `aiad_owner_db_password`, `aiad_app_db_password`, `aiad_worker_db_password`, `credentials_encryption_key`, `entra_client_secret`, `session_secret`, `openai_api_key`, `azure_openai_api_key`. `model_config` already has `hide_input_in_errors=True`.
  - `backend/tests/test_config.py` (new). Mark the tests with `@pytest.mark.req("REQ-070")` or `@pytest.mark.req("REQ-068")`, as `backend/tests/test_health.py` does.
  - `deploy/compose.e2e.yaml`: the CI and local-test override (never copied to a VM).
- **Who reads which secret** (`deploy/compose.yaml`; the e2e job starts `web`, `api` and `db`, and runs `migrate`):
  - `api`: the `x-ai` anchor (`OPENAI_API_KEY`, `AZURE_OPENAI_API_KEY`), `AIAD_APP_DB_PASSWORD`, `ENTRA_CLIENT_SECRET`, `SESSION_SECRET`, `CREDENTIALS_ENCRYPTION_KEY`, `WEBHOOK_SECRET_JIRA`, `WEBHOOK_SECRET_HUBSPOT`.
  - `db`: `POSTGRES_PASSWORD` and the three `AIAD_*_DB_PASSWORD` values (`deploy/db-init/01-roles.sh`).
  - `migrate`: `AIAD_OWNER_DB_PASSWORD`.
  - The `e2e-stack` job `env:` already sets the three `AIAD_*_DB_PASSWORD` values, `OPENAI_API_KEY` and the AI settings. Shell values override `--env-file` values. Leave the workflow file unchanged.
- Read first: `CLAUDE.md`, `project/project.yaml`. Standards: the `engineering-standards` skill.

## Changes
### Step 1: settings reject placeholder secrets (engineer)
- Add one `model_validator(mode="after")` to `Settings`. It loops over every field whose value is a `SecretStr`, so a new secret field is covered without a list to maintain.
- If a value starts with `#` after leading whitespace (`value.lstrip().startswith("#")`), raise `ValueError` with the upper-case variable name and a hint, for example `SESSION_SECRET starts with '#': it is a comment placeholder from .env.example, not a secret. Set a real value or leave it empty.` The message must never contain the value.
- Apply the check in **every** `AIAD_ENV`, `dev` included. Reason: the Dev environment on the VM runs with `AIAD_ENV=dev`, real Entra login and real source data (`data_rules` in `project/project.yaml`). An empty value stays allowed in dev, so local development does not change.
- Keep the existing "must be set when AIAD_ENV is not dev" checks unchanged.
- Known trade-off: a real secret that starts with `#` is refused. Generated secrets (base64 or hex, ADR-009) never start with `#`. Say this in the docstring.

### Step 2: CI-only secrets for the e2e stack (engineer)
- In `deploy/compose.e2e.yaml`, set every secret that `api` and `db` read and the job `env:` does not set:
  - `api.environment`: `SESSION_SECRET: ci-only-session-secret-not-a-secret`, `ENTRA_CLIENT_SECRET: ""`, `AZURE_OPENAI_API_KEY: ""`, `WEBHOOK_SECRET_JIRA: ""`, `WEBHOOK_SECRET_HUBSPOT: ""`. Keep the existing `CREDENTIALS_ENCRYPTION_KEY`.
  - `db.environment`: `POSTGRES_PASSWORD: ci-only-not-a-secret`.
- Replace the comment above `CREDENTIALS_ENCRYPTION_KEY` with one comment for the block: the values are fixed CI-only test values, not secrets; the e2e stack must not depend on the values in `.env.example` (AIAD-261).
- If `frontend/e2e/skeleton.spec.ts` needs a non-empty `ENTRA_CLIENT_SECRET`, use `ci-only-not-a-secret` instead of `""`.
- These values are not secrets. Do not put them in GitHub secrets.

### Step 3: tests (engineer)
In `backend/tests/test_config.py`:
- For each secret field, `Settings(...)` with the value `# secret` raises `ValueError`, and the message names the variable (parametrize over the `SecretStr` fields).
- The variants `"  # secret"` and `"#"` are rejected. `"x # note"` is not rejected by this check.
- The check applies with `aiad_env="dev"` and with `aiad_env="production"`.
- The error text does not contain `# secret` as an echoed value (assert on `str(exc)`; the hint may say `'#'`, but not the input).
- An empty secret is still allowed in dev (`Settings(aiad_env="dev")`).

### Step 4: `.env.example` (Tech Lead step, on this branch, before the merge)
The agent deny rule blocks this file, so the Tech Lead does this step.
- After the engineer's commits are green in CI, the Tech Lead commits on `fix/AIAD-261-env-secret-placeholders`: in `deploy/.env.example`, every secret line becomes `KEY=` with nothing after `=`, and the marker moves to its own comment line directly above, for example:
  ```
  # secret
  SESSION_SECRET=
  ```
  Keep any other text of the comment (for example the key format of `CREDENTIALS_ENCRYPTION_KEY`) on the comment line. Check every line of the file, not only `CREDENTIALS_ENCRYPTION_KEY`. Check also non-secret lines with a trailing comment and an empty value (`KEY=   # note`): the same rule makes their value `# note`.
- Quick check without reading the file in an agent: `grep -nE '^[A-Z0-9_]+=[[:space:]]*#' deploy/.env.example` prints nothing.
- CI `e2e-stack` must stay green on that commit. This proves that the e2e stack no longer depends on the quirk.

### Step 5: real VM `.env` (Tech Lead, with IT Operations; external AIAD-112)
- On the VM, run as the deploy user for each stack: `grep -cE '^[A-Z0-9_]+=[[:space:]]*#' /opt/stacks/aiad-dev/.env /opt/stacks/aiad-staging/.env`. It prints only counts, no values. Expected: `0` for each file.
- If a count is not 0: set a real value (or `KEY=` for an unused secret) before this PR deploys to Dev. Otherwise the api, worker and migrate refuse to start after the merge, and the deploy reports `"status":"failed"`. If `SESSION_SECRET` was `# secret`, generate a new one; the change signs out existing sessions.
- Record the result as a comment on AIAD-112 (`node scripts/backlog.mjs comment AIAD-112 "..."`), without any value.

## Constraints
- **Merge order:** the Tech Lead runs Step 5 before the merge, because the deploy to Dev starts on the merge.
- No new dependency. No change to `.github/workflows/` (so no workflow handoff), `deploy/compose.yaml` or `deploy/deploy.sh`.
- Error messages and logs never contain a secret value (REQ-070).
- One PR into `development`, Conventional Commits (`fix(config): ...`), under 150 changed lines. Agents never push: commit on the branch and tell the Orchestrator; the Tech Lead pushes, then the Orchestrator opens the PR.

## Out of scope
- A check in `deploy/deploy.sh`. It is installed root-owned in `/usr/local/bin` by IT Operations (AIAD-112), so each change needs a new review and install by IT Operations. The settings check covers every secret that the api, worker and migrate read. The only secret it does not cover is `POSTGRES_PASSWORD` (read by the `db` image); Step 4 and Step 5 cover it. If the Tech Lead wants a deploy-time check as well, it becomes a new task.
- Secrets that `Settings` does not read yet (`SMTP_PASSWORD`, `WEBHOOK_SECRET_*`). The tasks that add them inherit the check through the `SecretStr` loop.
- A list of other "known placeholder" values (YAGNI; the only placeholder source is the `#` marker).
- Production `.env` (AIAD-214, AIAD-216).

## Done when
- [ ] Acceptance checks:
  - Given any `SecretStr` setting with the value `# secret`, when `Settings` loads, then it raises a `ValueError` that names the variable and does not contain the value, in dev and outside dev.
  - Given an empty secret and `AIAD_ENV=dev`, when `Settings` loads, then it succeeds.
  - Given the e2e stack, when it starts with the current `deploy/.env.example`, then the api starts (this proves the overrides are complete, because the new check rejects any remaining `# secret`), and after the Tech Lead's Step 4 commit CI `e2e-stack` is still green.
  - The Tech Lead has done Step 5 and commented on AIAD-112.
- [ ] End-to-end check: `(cd backend && uv run pytest -q tests/test_config.py) && docker network create edge; export IMAGE_TAG=local; C="docker compose -p aiad-e2e --env-file deploy/.env.example -f deploy/compose.yaml -f deploy/compose.e2e.yaml"; AIAD_OWNER_DB_PASSWORD=ci-only-not-a-secret AIAD_APP_DB_PASSWORD=ci-only-not-a-secret AIAD_WORKER_DB_PASSWORD=ci-only-not-a-secret AI_PROVIDER=openai OPENAI_BASE_URL=https://ci.invalid/v1 OPENAI_API_KEY=ci-only-not-a-secret AI_CHAT_MODEL=ci-only-model AI_EMBEDDING_MODEL=ci-only-model sh -c "$C build web api && $C run --rm migrate && $C up -d --wait web api db && (cd frontend && E2E_BASE_URL=http://127.0.0.1:8080 npx playwright test e2e/skeleton.spec.ts --project=chromium --workers=1)"; $C down -v` (the variables are the CI-only values of the `e2e-stack` job `env:`)
- [ ] Tests named with the requirement IDs, coverage >= 80% on changed lines, lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the Tech Lead merges (risk:high).
