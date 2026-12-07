# AIAD-353: Remove tenant names from the public Dev and Staging deploy summary

**Story:** AIAD-25 · **Requirement IDs:** REQ-013, REQ-058, REQ-078 · **Labels:** backend, devops · **Estimate:** S · **Sprint:** not planned (rank 4061; the Tech Lead assigns it)
**Risk:** risk:medium — It changes what the deploy pipeline prints into public logs (data exposure) and the output contract of `aiad data-status`. No auth, no migration, no production config. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014). If the PR changes `deploy/` (for example `deploy/tests/`), name each changed path in the PR as FYI: `deploy/` is an always-check path.
**Depends on:** none
**Branch:** `fix/AIAD-353-deploy-summary-totals` off `development`

## Goal
The public GitHub Actions logs and job summaries of the Dev and Staging deploys show totals only: no tenant name, no tenant label and no per-tenant row. No value in the public output can be linked to one tenant from public data. An operator on the VM can still read the per-tenant status.

## Context
- Problem (Tech Lead 2026-12-07, main session): the repository is public for now, so the Actions logs are public. The Dev deploy summary prints tenant names and per-tenant data counts.
- Where the summary is built:
  - `backend/src/aiad/ops/data_status.py`, `data_status()`: one entry per tenant with `"tenant": <tenant_id>`, its connectors, jobs and table counts. The `tenant_id` of a real tenant is a company slug, so it is a name. The module docstring says "no name", but the tenant ID is one.
  - `backend/src/aiad/cli.py`: `aiad data-status` prints that JSON as one line (`_data_status`, the parser at line ~334).
  - `deploy/deploy.sh`: `collect_data` runs `docker compose run --rm -T migrate aiad data-status` and puts the line into the `data` block of the JSON summary on stdout (lines ~95-100 and the last `printf`).
- Where the summary is printed:
  - `.github/workflows/deploy-dev.yml`, step "Deploy over SSH" (lines ~251-262): `cat summary.json` (job log) and `jq . summary.json >> "$GITHUB_STEP_SUMMARY"` (job summary).
  - `.github/workflows/promote-staging.yml` (lines ~268-279): the same for Staging, with the same tenants.
  - `deploy/deploy.sh` writes docker output and the `aiad eval` report to stderr, which SSH copies into the job log. The deploy runs the synthetic set (`--set synthetic` is the default, `cli.py:337`), so the report names only the synthetic tenant `eval`. Check this; do not change it unless it prints a real tenant name.
- Why labels such as `t1`, `t2` do not work (review of PR #263): all tenants are seeded in one `INSERT` (`backend/migrations/versions/0002_app_tenancy.py:64`) with the same `created_at`, so an order by `created_at` falls back to the `tenant_id` order. The IDs are in that public migration, so a reader can reverse the labels. A flag that marks the eval tenant, if one were added, would also single out one tenant. A plain hash of a short, known tenant ID is just as easy to reverse.
- The deploy gate does not need a per-tenant view. In `deploy/deploy.sh`, `status` comes from the `pull`, `migrate`, `up`, `health` and `eval` steps only; the `data` block is best effort and never changes `status`. The workflows read only `.status` and `.images` from the summary.
- Tests: `backend/tests/ops/test_data_status.py` (fixtures in `backend/tests/ops/conftest.py`), `backend/tests/ops/test_cli.py`. The `deploy/tests/test_deploy.py` stub (`DATA_OUT`, line 28) is any one-line JSON object, because `deploy.sh` does not parse the block.

## Design
- The default output of `aiad data-status` (the one that `deploy.sh` prints) has totals over all tenants that are not `is_eval`, and nothing per tenant:
  - `connectors`: per source, the number of tenants with the connector enabled and with credentials, the sum of `rawRecords`, and per job type (`backfill`, `incremental`, `reconcile`) the number of newest runs per status (`success`, `failed`, `running`), the number of newest runs per error class (through the existing `_safe` filter), and `oldestEndedAt` (the oldest of the newest runs, the stalest tenant).
  - `jobs`: per job kind, the number of jobs per state.
  - `tables`: per table in `COUNTED_TABLES`, the sum of the rows.
- The output has no `tenants` key, no tenant ID, no display name, no label and no `isEval`. Eval tenants are left out of the totals; the eval step already reports on them.
- Add the flag `aiad data-status --by-tenant`. It prints today's per-tenant output (with the tenant IDs) for an operator on the VM. `deploy/deploy.sh` never passes it.

## Constraints
- No change in `.github/workflows/`. If the engineer finds that a workflow change is necessary, stop and tell the Orchestrator: a `.github/workflows/` change ends with a local commit that the Tech Lead pushes.
- No change in `scripts/` (a Tech Lead merge path), so the PR stays agent-mergeable.
- `deploy/deploy.sh` needs no change. If `deploy/tests/` changes (for example the `DATA_OUT` stub to the new shape), name the path in the PR (always-check path).
- Update the module docstring of `data_status.py` and `docs/runbook.md`, section "Data status in the deploy summary (AIAD-315)": the totals, the table "Usual causes of an empty screen" in terms of totals, and `--by-tenant` for the operator.
- Synthetic data only in tests (ADR-008, REQ-078). No real tenant name anywhere in the PR, the tests or the PR text.
- One PR into `development`, Conventional Commits, under 400 changed lines (expected about 150).

## Out of scope
- Deleting old workflow runs whose logs already hold tenant names. That is a Tech Lead action in GitHub; the Orchestrator reports it.
- Moving the summary to a private store or a private repository.
- The `worker` block and the other fields of the deploy summary.
- Anything else; note it as a comment on the item.

## Done when
- [ ] Given two synthetic tenants with 3 and 5 `raw.record` rows for one source, when `data_status()` runs, then the output shows 8 for that source and has no `tenants` key, no per-tenant entry and no `isEval` (REQ-013, REQ-078).
- [ ] No output value can be derived from public data: given synthetic tenants, then the serialized default output contains no tenant ID and no display name. Given the same data with the tenant IDs swapped (tenant A holds B's rows and runs, and B holds A's), then the default output is byte-for-byte the same. So no value links to one tenant (REQ-078).
- [ ] Given an `is_eval` tenant with rows, then its rows are not in the totals (REQ-078).
- [ ] Given newest runs `success` for one tenant and `failed` with `MassDeleteStopped` for another, then the source shows one `success`, one `failed`, the error class count and `oldestEndedAt` (REQ-058).
- [ ] Given `aiad data-status --by-tenant`, then the output is the per-tenant view with tenant IDs. Given `aiad data-status`, then stdout holds no tenant ID (REQ-078).
- [ ] `docs/runbook.md` ("Data status in the deploy summary") describes the totals and `--by-tenant`.
- [ ] After the merge and the next Dev deploy, the Orchestrator reads the `deploy-dev.yml` run: the log and the job summary show totals only and no tenant name. Record the result as a comment on the item.
- [ ] Tests: unit and integration tests in `backend/tests/ops/`. Every new test carries its requirement ID in the name and `@pytest.mark.req("REQ-0xx")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/ops && cd ../deploy && uvx --from pytest==8.4.2 pytest -q tests`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-353 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
