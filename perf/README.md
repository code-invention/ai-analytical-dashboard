# AIAD load and timing tests (AIAD-217)

These tests check REQ-071 (dashboards load in under 2 s), REQ-073 (50 users, error rate under 1%),
REQ-072 (AI answer time) and REQ-081 (1/n fair share of the provider limit).

**Status.** The scripts exist and a short smoke check was done (see the PR of AIAD-217).
The full 15-minute run with 50 users is a go-live step for people. It must run on the
Production-like stack (2 vCPU, 6 GB RAM, ADR-002). Agents never touch Production. No result of
that run exists yet. Do not treat any threshold as met before you record the run (last section).

## Files

| File | Purpose |
| --- | --- |
| `locustfile.py` | 50-user profile and the contention scenario |
| `checks.py` | Pass and fail rules (pure functions, unit tested in `test_checks.py`) |
| `provider_stub.py` | OpenAI-compatible stub: fixed answer, no cost |
| `requirements.txt` | Locust (MIT) and pytest, both pinned. Not part of the runtime image |
| `../frontend/e2e/perf-timing.spec.ts` | Playwright: navigation start to all widgets rendered |

## 1. Prepare the stack

1. Use a Production-like stack with its own database. Never use real customer data.
2. Seed 3 tenants with 24 months of synthetic data. The `perf` scale exists in
   `backend/src/aiad/synthetic/generator.py` (`SCALES`). Run once per tenant (the tenant must exist):
   `aiad seed-synthetic --tenant <tenant-key> --months 24 --scale perf`.
3. Create the prebuilt dashboards: `aiad seed-dashboards <tenant-key>` (or let the first import create them, REQ-094).
4. Point the API at the stub: start `python perf/provider_stub.py` on a host the API can reach and set
   `OPENAI_BASE_URL=http://<stub-host>:8099/v1` for the API. Set `AI_PROVIDER_TPM_LIMIT` to a small value
   (for example 60000) so that the contention scenario reaches the limit. Set the monthly AI caps of the 3 tenants
   high enough that the caps do not stop the run.
5. Create one Management session per user and tenant. The login uses Entra, so a script cannot log in.
   A person creates the sessions with `aiad.auth.session.create_login_session` in the API container
   (one synthetic identity per user, one Entra group mapped to the Management role with
   `aiad tenant-groups set <tenant> management <group-id>`). Store only the raw session ID, never a token
   of a real user. Write one line per session to a file outside git:
   `tenant_label,session_cookie_value` (for example `t1,<id>`). Lines that start with `#` are ignored.
   This session step is not automated and not tested yet: it is part of the follow-up item.

```
pip install -r perf/requirements.txt
export TARGET=https://<perf-host>             # from your environment, never commit it
export PERF_SESSIONS_FILE=/secure/path/sessions.csv
```

## 2. Profile run (REQ-071, REQ-073)

```
locust -f perf/locustfile.py --headless -u 50 -r 5 -t 15m --host $TARGET --csv perf/out
```

`-u 50` gives 40 dashboard users (weight 4) and 10 chat users (weight 1). Each dashboard load is
reported as one request named `REQ-071 load <dashboard>`. The timer starts after the dashboard list
call. It covers the data requests of one dashboard: the detail call and the batch query for the
Management Overview and Capacity and Delivery; the client list and the page data for Client 360.
These lines are synthetic (method `LOAD`). The error rate of REQ-073 does not count them.

| Rule | Pass | Fail |
| --- | --- | --- |
| p95 of each `REQ-071 load ...` line | below 2000 ms | 2000 ms or more |
| Error rate of all requests (REQ-073) | below 1% | 1% or more, or no request |

A chat answer refused with 429 and `Retry-After` is the designed fair-share answer. It counts as a success.
The script writes `perf/out-profile-verdict.json` and exits with code 1 on a failed rule.
REQ-072 (median 15 s, maximum 30 s) comes from the evaluation set (`aiad eval`) on the real provider,
not from the stub. The stub only keeps the chat load free of cost.

## 3. Contention run (REQ-081)

```
PERF_SCENARIO=contention locust -f perf/locustfile.py --headless -u 30 -r 10 -t 5m --host $TARGET --csv perf/out
```

Run it as one Locust process. Do not use `--processes` or workers: the grant counters live in one
process, so a split run shows an empty share and the verdict is FAIL.

All users send chat messages at full speed. The sessions file must hold sessions of all 3 tenants.
A tenant that has users but gets no grant counts in n and fails the share rule.
The script counts the provider grants per tenant: a 200 on a chat message means the first provider call was
granted, a 429 means it was refused. The verdict file `perf/out-contention-verdict.json` lists grants, refusals
and shares.

| Rule | Pass | Fail |
| --- | --- | --- |
| Share of grants of each active tenant (REQ-081) | at least 1/n minus 5 points (n = tenants, about 28.3% for 3) | below that, fewer than 2 tenants, or no grant |

The 5-point tolerance covers whole-request grants and the start of the window. A smaller tolerance needs a decision by the Tech Lead.
The run counts requests, not tokens; the stub prompt size is the same for all tenants, so the count is a fair proxy.

## 4. Playwright timing (REQ-071)

```
cd frontend
PERF_BASE_URL=$TARGET PERF_SESSION_COOKIE=<one session id> PERF_RUNS=10 \
  npx playwright test e2e/perf-timing.spec.ts --project=chromium --workers=1
```

Without `PERF_BASE_URL` and `PERF_SESSION_COOKIE` the tests skip, so the normal CI run stays green.
Each test measures navigation start to all widgets rendered, 10 times, and fails when the p95 is 2000 ms or more.
Run it while the Locust profile runs, to see the load time in a real browser under load.

## 5. Record the result

Fill in a short note in the tracker item of the follow-up (title: "Run the AIAD-217 load test on the
Production-like stack"), and attach `perf/out_stats.csv` and the two verdict files:
date, commit SHA, stack size, p95 per dashboard, error rate, shares per tenant, PASS or FAIL.
The QA report (`docs/qa-report.md`) takes the result from there. Do not commit session files.

## Dependency note

Locust (MIT) and pytest are only in `perf/requirements.txt`, pinned to exact versions.
The transitive dependencies are not pinned. They are outside the SBOM and the audit until the CI follow-up item is done. The backend image and its `uv.lock` do not contain them.
Run the unit tests of the rules with `pytest perf` (inside the perf virtual environment).
