"""Script tests for deploy/deploy.sh with a stub `docker` (and `id`) on PATH."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "deploy.sh"
SHA = "0123456789abcdef0123456789abcdef01234567"
DIGEST_WEB = "sha256:" + "a" * 64
DIGEST_API = "sha256:" + "b" * 64
# What `docker compose ps --format json worker` prints: far more than the four fields we keep.
WORKER_PS = json.dumps(
    {
        "ID": "cid-worker",
        "Image": "ghcr.io/x/api:secret-image-tag",
        "Command": "aiad-worker --token=secret-command-arg",
        "Labels": "com.docker.compose.project=aiad-dev,secret-label=1",
        "Publishers": [{"URL": "0.0.0.0", "TargetPort": 9999}],
        "State": "running",
        "Health": "",
        "ExitCode": 0,
    }
)
DATA_OUT = json.dumps({"tenants": [{"tenant": "t1", "connectors": [], "jobs": {}, "tables": {}}]})
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(BASH is None, reason="bash needed")

DOCKER_STUB = """#!/usr/bin/env bash
echo "$*" >> "$STUB_LOG"
[[ -n "${STUB_FAIL:-}" && "$*" == *"$STUB_FAIL"* ]] && exit 1
case "$*" in
  "compose ps -q web") echo cid-web ;;
  "compose ps -q api") echo cid-api ;;
  "inspect --format {{.Image}} cid-web") echo img-web ;;
  "inspect --format {{.Image}} cid-api") echo img-api ;;
  "image inspect --format {{index .RepoDigests 0}} img-web") echo "ghcr.io/x/web@$DIGEST_WEB" ;;
  "image inspect --format {{index .RepoDigests 0}} img-api") echo "ghcr.io/x/api@$DIGEST_API" ;;
  "compose ps -q worker") echo cid-worker ;;
  "inspect --format {{.RestartCount}} cid-worker") echo 2 ;;
  "compose ps --format json worker") echo "${STUB_WORKER_PS-$WORKER_PS}" ;;
  *"aiad data-status --help"*) [[ "${STUB_DATA_CLI:-0}" == 1 ]] || exit 1 ;;
  *"aiad data-status"*) [[ "${STUB_DATA_CLI:-0}" == 1 ]] || exit 1; echo "${STUB_DATA_OUT-$DATA_OUT}" ;;
  *"aiad tenants live-keys"*) printf '%b' "${STUB_KEYS-t1\\n}" ;;
  *"aiad eval --set management"*) cat >/dev/null; echo "${STUB_EVAL_OUT_MANAGEMENT-management score 0.95 (10 cases)}" ;;
  *"aiad eval"*) echo "${STUB_EVAL_OUT-synthetic score 0.90 (10 cases)}" ;;
esac
exit 0
"""

WEB_DIGEST_CASE = '"image inspect --format {{index .RepoDigests 0}} img-web")'

BAD_INPUTS = [
    "deploy abc; rm -rf /",
    SHA,
    f"deploy {SHA} extra",
    f"deploy {SHA.upper()}",
    "deploy abc",
    f"deploy {SHA}\nid",
    "",
]


def write_stub(path, text):
    path.write_text(text, newline="\n")
    path.chmod(0o755)


@pytest.fixture
def env(tmp_path):
    stubs = tmp_path / "bin"
    stubs.mkdir()
    write_stub(stubs / "docker", DOCKER_STUB)
    write_stub(stubs / "id", '#!/usr/bin/env bash\necho "$STUB_USER"\n')
    stack = tmp_path / "stacks" / "aiad-dev"
    stack.mkdir(parents=True)
    log = tmp_path / "docker.log"
    log.write_text("")
    base = {
        **os.environ,
        "PATH": f"{stubs.as_posix()}{os.pathsep}{os.environ['PATH']}",
        "AIAD_STACKS_ROOT": (tmp_path / "stacks").as_posix(),
        "AIAD_HEALTH_TRIES": "2",
        "AIAD_HEALTH_DELAY": "0",
        "STUB_LOG": log.as_posix(),
        "STUB_USER": "deploy-dev",
        "DIGEST_WEB": DIGEST_WEB,
        "DIGEST_API": DIGEST_API,
        "WORKER_PS": WORKER_PS,
        "DATA_OUT": DATA_OUT,
    }
    return base, stack, log


def run(env, command, **extra):
    base, _, log = env
    proc = subprocess.run(
        [BASH, str(SCRIPT)],
        env={**base, "SSH_ORIGINAL_COMMAND": command, **extra},
        capture_output=True,
        text=True,
        check=False,
    )
    calls = [x for x in log.read_text().splitlines() if x]
    return proc, calls


@pytest.mark.req("REQ-084")
@pytest.mark.parametrize("command", BAD_INPUTS)
def test_req_084_rejects_other_input_without_docker(env, command):
    proc, calls = run(env, command)
    assert proc.returncode == 2
    assert calls == []


@pytest.mark.req("REQ-084")
@pytest.mark.parametrize("user", ["root", "deploy-prod", "deploy-dev2", "deploy"])
def test_req_084_rejects_other_users_without_docker(env, user):
    proc, calls = run(env, f"deploy {SHA}", STUB_USER=user)
    assert proc.returncode == 2
    assert calls == []


@pytest.mark.req("REQ-084")
def test_req_084_deploy_pulls_and_starts_the_sha_tag(env):
    proc, calls = run(env, f"deploy {SHA}")
    assert proc.returncode == 0, proc.stderr
    order = ["compose pull", "compose run --rm migrate", "compose up -d"]
    assert [c for c in calls if c in order] == order
    out = json.loads(proc.stdout)
    assert out["env"] == "dev" and out["sha"] == SHA and out["status"] == "ok"
    assert (out["pull"], out["migrate"], out["up"], out["health"]) == ("ok",) * 4
    assert out["eval"] == "ok"


@pytest.mark.req("REQ-084")
def test_req_084_image_tag_is_the_sha(env):
    _, stack, _ = env
    write_stub(
        stack.parents[1] / "bin" / "docker",
        '#!/usr/bin/env bash\necho "$*|$IMAGE_TAG" >> "$STUB_LOG"\n',
    )
    _, calls = run(env, f"deploy {SHA}")
    assert f"compose pull|{SHA}" in calls
    assert f"compose run --rm migrate|{SHA}" in calls
    assert f"compose up -d|{SHA}" in calls


@pytest.mark.req("REQ-084")
def test_req_084_summary_holds_image_digests(env):
    proc, _ = run(env, f"deploy {SHA}")
    assert json.loads(proc.stdout)["images"] == {"web": DIGEST_WEB, "api": DIGEST_API}


@pytest.mark.req("REQ-084")
def test_req_084_staging_user_selects_staging_stack(env):
    _, stack, _ = env
    (stack.parent / "aiad-staging").mkdir()
    proc, _ = run(env, f"deploy {SHA}", STUB_USER="deploy-staging")
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["env"] == "staging"


@pytest.mark.req("REQ-062")
def test_req_062_failing_health_check_fails_the_deploy(env):
    proc, calls = run(env, f"deploy {SHA}", STUB_FAIL="wget")
    out = json.loads(proc.stdout)
    assert proc.returncode == 1
    assert out["status"] == "failed" and out["health"] == "failed"
    assert out["eval"] == "skipped" and out["images"] == {}
    assert sum("wget" in c for c in calls) == 2


@pytest.mark.req("REQ-084")
@pytest.mark.parametrize(
    "failing,key", [("compose pull", "pull"), ("run --rm migrate", "migrate"), ("up -d", "up")]
)
def test_req_084_a_failed_step_stops_later_steps(env, failing, key):
    proc, calls = run(env, f"deploy {SHA}", STUB_FAIL=failing)
    out = json.loads(proc.stdout)
    assert proc.returncode == 1 and out["status"] == "failed" and out[key] == "failed"
    later = {"pull": "migrate", "migrate": "up -d", "up": "wget"}[key]
    assert not any(later in c for c in calls)


@pytest.mark.req("REQ-041")
@pytest.mark.parametrize(
    "line",
    [
        "EVAL_SMOKE_CASES=10",
        "EVAL_SMOKE_CASES=10   # Dev and Staging: 10 cases",
        'EVAL_SMOKE_CASES="10"',
        "EVAL_SMOKE_CASES='10'  ",
        "EVAL_SMOKE_CASES=10\r",
    ],
)
def test_req_041_eval_runs_with_cases_from_env_file(env, line):
    _, stack, _ = env
    (stack / ".env").write_text(f"{line}\nSOME_SECRET=synthetic-value\n")
    proc, calls = run(env, f"deploy {SHA}")
    out = json.loads(proc.stdout)
    assert proc.returncode == 0 and out["eval"] == "ok"
    assert "compose exec -T api aiad eval --cases 10" in calls
    assert "synthetic-value" not in proc.stdout + proc.stderr


@pytest.mark.req("REQ-041")
@pytest.mark.parametrize("content", [None, "SOME_SECRET=synthetic-value\n"])
def test_req_041_no_cases_line_runs_the_full_set(env, content):
    _, stack, _ = env
    if content is not None:
        (stack / ".env").write_text(content)
    proc, calls = run(env, f"deploy {SHA}")
    assert proc.returncode == 0 and json.loads(proc.stdout)["eval"] == "ok"
    assert "compose exec -T api aiad eval --cases 0" in calls


@pytest.mark.req("REQ-041")
@pytest.mark.parametrize("value", ["ten", "10x", '"10'])
def test_req_041_malformed_cases_line_fails_without_eval(env, value):
    _, stack, _ = env
    (stack / ".env").write_text(f"EVAL_SMOKE_CASES={value}\n")
    proc, calls = run(env, f"deploy {SHA}")
    out = json.loads(proc.stdout)
    assert proc.returncode == 1 and out["eval"] == "failed" and out["status"] == "failed"
    assert not any("--cases" in c for c in calls)
    assert value not in proc.stderr


@pytest.mark.req("REQ-041")
def test_req_041_failed_eval_fails_the_deploy(env):
    proc, _ = run(env, f"deploy {SHA}", STUB_FAIL="eval --cases")
    out = json.loads(proc.stdout)
    assert proc.returncode == 1 and out["eval"] == "failed" and out["status"] == "failed"


@pytest.mark.req("REQ-080")
@pytest.mark.parametrize("out", ["WARNING: no evaluation cases found, eval skipped (tenant eval)", ""])
def test_req_080_no_cases_warning_with_exit_0_fails_the_deploy(env, out):
    proc, _ = run(env, f"deploy {SHA}", STUB_EVAL_OUT=out)
    summary = json.loads(proc.stdout)
    warned = bool(out)
    assert (proc.returncode, summary["eval"]) == ((1, "failed") if warned else (0, "ok"))


@pytest.mark.req("REQ-041")
def test_req_041_eval_runs_without_a_help_probe_and_a_failed_exec_fails(env):
    proc, calls = run(env, f"deploy {SHA}", STUB_FAIL="compose exec -T api aiad")
    assert proc.returncode == 1 and json.loads(proc.stdout)["eval"] == "failed"
    assert not any("--help" in c and "eval" in c for c in calls)


@pytest.mark.req("REQ-084")
def test_req_084_missing_image_digest_fails_the_deploy(env):
    proc, _ = run(env, f"deploy {SHA}", STUB_FAIL="image inspect")
    out = json.loads(proc.stdout)
    assert proc.returncode == 1 and out["status"] == "failed" and out["images"] == {}
    assert "image digests not found" in proc.stderr


@pytest.mark.req("REQ-084")
@pytest.mark.parametrize(
    "case,stub",
    [
        ("empty ps", '"compose ps -q web") ;;'),
        ("no digest", WEB_DIGEST_CASE + ' echo "" ;;'),
        ("bad digest", WEB_DIGEST_CASE + ' echo "x@sha256:zz" ;;'),
    ],
)
def test_req_084_invalid_image_digest_fails_the_deploy(env, case, stub):
    _, stack, _ = env
    # The first matching case wins, so the override goes in front of the default stub cases.
    write_stub(
        stack.parents[1] / "bin" / "docker",
        DOCKER_STUB.replace('case "$*" in\n', f'case "$*" in\n  {stub}\n', 1),
    )
    proc, _ = run(env, f"deploy {SHA}")
    out = json.loads(proc.stdout)
    assert proc.returncode == 1 and out["status"] == "failed" and out["images"] == {}, case


@pytest.mark.req("REQ-084")
def test_req_084_missing_stack_folder_exits_2_without_docker(env):
    _, stack, _ = env
    stack.rmdir()
    proc, calls = run(env, f"deploy {SHA}")
    assert proc.returncode == 2 and proc.stdout == "" and calls == []


@pytest.mark.req("REQ-084")
@pytest.mark.parametrize("name", ["AIAD_HEALTH_TRIES", "AIAD_HEALTH_DELAY"])
def test_req_084_rejects_non_numeric_health_settings(env, name):
    proc, calls = run(env, f"deploy {SHA}", **{name: "a[$(id)]"})
    assert proc.returncode == 2 and calls == []


@pytest.mark.req("REQ-058")
def test_req_058_summary_holds_data_status_from_the_api_cli(env):
    proc, calls = run(env, f"deploy {SHA}", STUB_DATA_CLI="1")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["data"] == json.loads(DATA_OUT)
    assert "compose run --rm -T migrate aiad data-status" in calls


@pytest.mark.req("REQ-078")
def test_req_078_worker_block_has_exactly_four_keys_and_no_other_ps_field(env):
    proc, _ = run(env, f"deploy {SHA}")
    out = json.loads(proc.stdout)
    assert out["worker"] == {"state": "running", "health": "", "exitCode": 0, "restartCount": 2}
    for secret in ("secret-image-tag", "secret-command-arg", "secret-label", "9999"):
        assert secret not in proc.stdout + proc.stderr


@pytest.mark.req("REQ-058")
@pytest.mark.parametrize(
    "extra",
    [
        {},  # the image has no data-status command
        {"STUB_DATA_CLI": "1", "STUB_FAIL": "aiad data-status"},
        {"STUB_DATA_CLI": "1", "STUB_DATA_OUT": "Traceback secret"},
        {"STUB_DATA_CLI": "1", "STUB_DATA_OUT": ""},
    ],
)
def test_req_058_missing_or_failing_data_status_gives_null_and_keeps_ok(env, extra):
    proc, _ = run(env, f"deploy {SHA}", **extra)
    out = json.loads(proc.stdout)
    assert proc.returncode == 0
    assert out["data"] is None and out["status"] == "ok"
    assert "secret" not in proc.stdout


@pytest.mark.req("REQ-058")
@pytest.mark.parametrize("ps", ["", "not json", '{"State":"running"}'])
def test_req_058_unreadable_worker_status_gives_null_and_keeps_ok(env, ps):
    proc, _ = run(env, f"deploy {SHA}", STUB_WORKER_PS=ps)
    out = json.loads(proc.stdout)
    assert proc.returncode == 0
    assert out["worker"] is None and out["status"] == "ok"


LIST_CALL = "compose run --rm -T migrate aiad tenants live-keys"


def management_call(key):
    return f"compose exec -T api aiad eval --set management --tenant {key}"


def staging(env):
    env[1].parent.joinpath("aiad-staging").mkdir()


@pytest.mark.req("REQ-080")
def test_req_080_staging_lists_keys_in_migrate_and_runs_each_tenant_in_api(env):
    staging(env)
    proc, calls = run(env, f"deploy {SHA}", STUB_USER="deploy-staging", STUB_KEYS="t1\nt2\n")
    evals = [c for c in calls if "aiad eval" in c or "live-keys" in c]
    assert proc.returncode == 0 and json.loads(proc.stdout)["eval"] == "ok"
    assert evals == [
        "compose exec -T api aiad eval --cases 0",
        LIST_CALL,
        management_call("t1"),
        management_call("t2"),
    ]
    # The owner role is only in migrate: no `aiad eval --set management` without --tenant, no
    # key listing in the api service.
    assert not any("exec -T api aiad tenants" in c for c in calls)
    assert not any(c.endswith("--set management") for c in calls)


@pytest.mark.req("REQ-080")
def test_req_080_dev_never_runs_the_management_set(env):
    proc, calls = run(env, f"deploy {SHA}")
    assert proc.returncode == 0
    assert not any("--set management" in c or "live-keys" in c for c in calls)


@pytest.mark.req("REQ-080")
@pytest.mark.parametrize("failure", ["exit", "no_cases", "list_fails", "no_tenant", "bad_key"])
def test_req_080_a_failed_management_run_fails_the_staging_deploy(env, failure):
    staging(env)
    extra = {}
    if failure == "exit":
        extra["STUB_FAIL"] = management_call("t1")
    if failure == "no_cases":
        extra["STUB_EVAL_OUT_MANAGEMENT"] = "WARNING: no evaluation cases found, eval skipped (tenant t1)"
    if failure == "list_fails":
        extra["STUB_FAIL"] = "live-keys"
    if failure == "no_tenant":
        extra["STUB_KEYS"] = ""
    if failure == "bad_key":
        extra["STUB_KEYS"] = "t1; rm -rf /\n"
    proc, calls = run(env, f"deploy {SHA}", STUB_USER="deploy-staging", **extra)
    out = json.loads(proc.stdout)
    assert proc.returncode == 1 and out["eval"] == "failed" and out["status"] == "failed"
    if failure == "bad_key":
        assert not any("--set management" in c for c in calls)


@pytest.mark.req("REQ-080")
def test_req_080_one_failing_tenant_does_not_stop_the_others(env):
    staging(env)
    proc, calls = run(
        env,
        f"deploy {SHA}",
        STUB_USER="deploy-staging",
        STUB_KEYS="t1\nt2\n",
        STUB_FAIL=management_call("t1"),
    )
    assert proc.returncode == 1
    assert management_call("t2") in calls


# Production (AIAD-214, ADR-014): the forced command takes the image digests and never a tag.
PROD_COMMAND = f"deploy {SHA} {DIGEST_WEB} {DIGEST_API}"
PROD_OVERRIDE = Path(__file__).resolve().parents[1] / "compose.prod.yaml"


def production(env, with_override=True):
    _, stack, _ = env
    prod_stack = stack.parent / "aiad-prod"
    prod_stack.mkdir()
    if with_override:
        (prod_stack / "compose.prod.yaml").write_text("services: {}\n")


@pytest.mark.req("REQ-064")
@pytest.mark.parametrize(
    "command",
    [
        f"deploy {SHA}",
        f"deploy {SHA} {DIGEST_WEB}",
        f"deploy {SHA} {DIGEST_WEB} {DIGEST_API} extra",
        f"deploy {SHA} {DIGEST_WEB} sha256:{'b' * 63}",
        f"deploy {SHA} {DIGEST_WEB} sha256:{'B' * 64}",
        f"deploy {SHA} {DIGEST_WEB} sha256:{'g' * 64}",
        f"deploy {SHA} {DIGEST_WEB} {'b' * 64}",
        f"deploy {SHA} {DIGEST_WEB} latest",
        f"deploy {SHA} {DIGEST_WEB} {DIGEST_API}\nid",
        f"deploy {SHA[:10]} {DIGEST_WEB} {DIGEST_API}",
    ],
)
def test_req_064_prod_rejects_any_other_form_without_docker(env, command):
    production(env)
    proc, calls = run(env, command, STUB_USER="deploy-prod")
    assert proc.returncode == 2
    assert calls == []


@pytest.mark.req("REQ-064")
def test_req_064_prod_pulls_the_digests_and_no_image_uses_a_tag(env):
    production(env)
    _, stack, _ = env
    write_stub(
        stack.parent.parent / "bin" / "docker",
        '#!/usr/bin/env bash\necho "$*|$AIAD_WEB_DIGEST|$AIAD_API_DIGEST|$COMPOSE_FILE" >> "$STUB_LOG"\n',
    )
    proc, calls = run(env, PROD_COMMAND, STUB_USER="deploy-prod")
    pull = f"compose pull|{DIGEST_WEB}|{DIGEST_API}|compose.yaml:compose.prod.yaml"
    assert pull in calls
    assert f"compose up -d|{DIGEST_WEB}|{DIGEST_API}|compose.yaml:compose.prod.yaml" in calls
    images = [x for x in PROD_OVERRIDE.read_text().splitlines() if x.strip().startswith("image:")]
    assert len(images) == 2
    assert all(re.search(r"/(web|api)@\$\{AIAD_(WEB|API)_DIGEST:\?", line) for line in images)


@pytest.mark.req("REQ-064")
def test_req_064_prod_deploy_runs_all_steps_and_reports_ok(env):
    production(env)
    proc, calls = run(env, PROD_COMMAND, STUB_USER="deploy-prod")
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["env"] == "prod" and out["sha"] == SHA and out["status"] == "ok"
    order = ["compose pull", "compose run --rm migrate", "compose up -d"]
    assert [c for c in calls if c in order] == order


@pytest.mark.req("REQ-064")
def test_req_064_prod_collects_no_tenant_data_worker_status_or_eval(env):
    production(env)
    proc, calls = run(env, PROD_COMMAND, STUB_USER="deploy-prod", STUB_DATA_CLI="1")
    out = json.loads(proc.stdout)
    assert proc.returncode == 0, proc.stderr
    assert out["data"] is None and out["worker"] is None and out["eval"] == "skipped"
    assert not any("aiad" in c or "--format json" in c for c in calls)
    assert "t1" not in proc.stdout


PROD_WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / ("deploy-" + "prod.yml")


@pytest.mark.req("REQ-064")
def test_req_064_gate_check_accepts_only_a_signed_approval_in_the_frontmatter():
    text = PROD_WORKFLOW.read_text(encoding="utf-8")
    script = re.search(r"^  GATE_CHECK: '(.*)'$", text, re.M).group(1)
    assert text.count('awk "$GATE_CHECK"') == 2  # both jobs use the same check

    def accepts(content):
        return subprocess.run(["awk", script], input=content.encode(), check=False).returncode == 0

    def gate(status="approved", decided_by="Tech Lead", body=""):
        return f"---\ngate: 4\nstatus: {status}\ndecided_by: {decided_by}\n---\n{body}"

    gate3 = Path(__file__).resolve().parents[2] / "project" / "decisions" / "gate-3.md"
    assert accepts(gate3.read_text(encoding="utf-8"))  # a real approved gate file
    assert accepts(gate())
    assert accepts(gate("approved       # pending | approved | rejected"))
    for bad in ["approved-pending", "approvedX", "pending # approved", "rejected"]:
        assert not accepts(gate(bad)), bad
    assert not accepts(gate("pending", body="status: approved\n"))
    assert not accepts(gate(decided_by=""))
    assert not accepts(gate(decided_by="   # name"))
    assert not accepts("status: approved\ndecided_by: Tech Lead\n")
    assert not accepts("---\nstatus: approved\ndecided_by: Tech Lead\n")
    assert not accepts("")


@pytest.mark.req("REQ-064")
def test_req_064_prod_without_the_override_file_exits_2_without_docker(env):
    production(env, with_override=False)
    proc, calls = run(env, PROD_COMMAND, STUB_USER="deploy-prod")
    assert proc.returncode == 2
    assert calls == []


@pytest.mark.req("REQ-064")
@pytest.mark.parametrize("user", ["deploy-dev", "deploy-staging"])
def test_req_064_dev_and_staging_reject_the_digest_form_without_docker(env, user):
    production(env)
    proc, calls = run(env, PROD_COMMAND, STUB_USER=user)
    assert proc.returncode == 2
    assert calls == []
