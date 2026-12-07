# AIAD-353: Remove tenant names from the public Dev and Staging deploy summary

**Story:** AIAD-25 · **Requirement IDs:** REQ-013, REQ-058, REQ-078 · **Labels:** devops · **Estimate:** S · **Sprint:** not planned (the Tech Lead assigns it)
**Risk:** risk:medium — It changes what the deploy pipeline prints into public logs (data exposure) and the output contract of `aiad data-status`. No auth, no migration, no production config. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014). If the PR changes `deploy/` (for example `deploy/tests/`), name each changed path in the PR as FYI: `deploy/` is an always-check path.
**Depends on:** none
**Branch:** `fix/AIAD-353-anonymous-deploy-summary` off `development`

## Goal
The public GitHub Actions logs and job summaries of the Dev and Staging deploys show no tenant name. They still show the counts, states and error classes per tenant, so the summary keeps its use for diagnosis (AIAD-315). An operator on the VM can still map each anonymous label to its tenant.

## Context
- Problem (Tech Lead 2026-12-07, main session): the repository is public for now, so the Actions logs are public. The Dev deploy summary prints tenant names and per-tenant data counts.
- Where the summary is built:
  - `backend/src/aiad/ops/data_status.py`, `data_status()`: one entry per tenant with `"tenant": <tenant_id>` (line ~111). The `tenant_id` of a real tenant is a company slug, so it is a name. The module docstring says "no name", but the tenant ID is one.
  - `backend/src/aiad/cli.py`: `aiad data-status` prints that JSON as one line (`_data_status`, the parser at line ~334).
  - `deploy/deploy.sh`: `collect_data` runs `docker compose run --rm -T migrate aiad data-status` and puts the line into the `data` block of the JSON summary on stdout (lines ~95-100 and the last `printf`).
- Where the summary is printed:
  - `.github/workflows/deploy-dev.yml`, step "Deploy over SSH" (lines ~251-262): `cat summary.json` (job log) and `jq . summary.json >> "$GITHUB_STEP_SUMMARY"` (job summary).
  - `.github/workflows/promote-staging.yml` (lines ~268-279): the same for Staging. Staging has the same tenants, so it leaks the same names.
  - `deploy/deploy.sh` writes docker output and the `aiad eval` report to stderr, which SSH copies into the job log. The deploy runs the synthetic set (`--set synthetic` is the default, `cli.py:337`), so the report names only the synthetic tenant `eval`. Check this; do not change it unless it prints a real tenant name.
- The fix in one place: change `data_status()` so that the summary has no tenant ID. Then neither workflow and no deploy script needs a change.
- Tests: `backend/tests/ops/test_data_status.py` (its fixture tenant comes from `backend/tests/ops/conftest.py`), `backend/tests/ops/test_cli.py`. The `deploy/tests/test_deploy.py` stub already uses the label `t1` (`DATA_OUT`, line 28), so it needs no change.

## Constraints
- In the default output of `aiad data-status`, each tenant entry has `"tenant": "t<n>"` in place of the tenant ID. `<n>` counts from 1 in the order of `app.tenant.created_at`, then `tenant_id`, so a label stays the same when a new tenant is added. Add `"isEval": <app.tenant.is_eval>`, so the synthetic tenant is still clear.
- Do not use a plain hash of the tenant ID: the tenant IDs are short and easy to guess, so a hash is easy to reverse.
- Add the flag `aiad data-status --names`. With it, the output also maps each label to its tenant ID. An operator runs it on the VM only. `deploy/deploy.sh` never passes it; add a test in `backend/tests/ops/test_cli.py` that the default output has no tenant ID.
- No other field changes. Counts, states, timestamps and error classes stay.
- Update the module docstring of `data_status.py` and `docs/runbook.md`, section "Data status in the deploy summary (AIAD-315)": the labels, `isEval`, and `--names` for the operator.
- Path rules (`code-host` skill):
  - This design changes no file in `.github/workflows/`. If the engineer finds that a workflow change is necessary, stop and tell the Orchestrator: a `.github/workflows/` change ends with a local commit that the Tech Lead pushes.
  - This design changes nothing in `scripts/` (a Tech Lead merge path), so the PR stays agent-mergeable. Do not change `scripts/`.
  - `deploy/deploy.sh` needs no change. If `deploy/tests/` changes, name the path in the PR (always-check path).
- Synthetic data only in tests (ADR-008, REQ-078). No real tenant name anywhere in the PR, the tests or the PR text.
- One PR into `development`, Conventional Commits, under 400 changed lines (expected about 120).

## Out of scope
- Deleting old workflow runs whose logs already hold tenant names. That is a Tech Lead action in GitHub; the Orchestrator reports it.
- Moving the summary to a private store, or a private repository.
- Any other field of the deploy summary.
- Anything else; note it as a comment on the item.

## Done when
- [ ] Given two synthetic tenants created one after the other, when `data_status()` runs, then the entries have `"tenant": "t1"` and `"tenant": "t2"` in creation order, an `isEval` flag, and no tenant ID anywhere in the JSON (REQ-078, REQ-013).
- [ ] Given a third tenant created later, then the first two labels do not change (REQ-058).
- [ ] Given `aiad data-status`, then stdout holds no tenant ID; given `aiad data-status --names`, then it also holds the label-to-tenant map (REQ-078).
- [ ] The counts, `lastRuns` and `jobs` of each tenant entry are the same as before (REQ-013, REQ-058).
- [ ] `docs/runbook.md` ("Data status in the deploy summary") describes the labels, `isEval` and `--names`.
- [ ] After the merge and the next Dev deploy, the Orchestrator reads the `deploy-dev.yml` run: the log and the job summary show `t1`, `t2`, ... and no tenant name. Record the result as a comment on the item.
- [ ] Tests: unit and integration tests in `backend/tests/ops/`. Every new test carries its requirement ID in the name and `@pytest.mark.req("REQ-0xx")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/ops && cd ../deploy && uvx --from pytest==8.4.2 pytest -q tests`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-353 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
