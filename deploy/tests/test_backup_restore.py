"""Script tests for deploy/backup.sh and deploy/restore.sh with stub docker, age, aws, mail on PATH."""

import io
import os
import shutil
import subprocess
import tarfile
from datetime import date, timedelta
from pathlib import Path

import pytest

DEPLOY = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash")
RECIPIENT = "age1testrecipient"
PLAIN_DUMP = "PLAIN-DUMP-MARKER"

pytestmark = pytest.mark.skipif(BASH is None, reason="bash needed")

DOCKER = """#!/usr/bin/env bash
echo "$*" >> "$STUB_LOG"
case "$*" in
  *"compose -p aiad-dev ps -q"*) echo "${STUB_DEV_RUNNING:-}" ;;
  *pg_dump*) echo PLAIN-DUMP-MARKER ;;
  *"tar -C"*) echo PLAIN-UPLOADS-MARKER ;;
  *pg_restore*) cat > "$STUB_DIR/restored" ;;
  *psql*) echo 12 ;;
esac
exit 0
"""
AGE = """#!/usr/bin/env bash
echo "age $*" >> "$STUB_LOG"
if [[ "$1" == -d ]]; then
  src="${@: -1}"
  if [[ "$src" == *uploads* ]]; then cat "$STUB_TAR"; else tail -c +5 "$src"; fi
  exit 0
fi
[[ "$*" == *"-r $STUB_RECIPIENT"* ]] || exit 9
out=""; while [[ $# -gt 0 ]]; do [[ "$1" == -o ]] && out="$2"; shift; done
{ printf 'ENC:'; cat; } > "$out"
"""
AWS = """#!/usr/bin/env bash
echo "aws $*" >> "$STUB_LOG"
[[ "$1" == --endpoint-url ]] && shift 2
case "$2" in
  cp)
    src="${@: -2:1}"; dst="${@: -1}"
    if [[ "$dst" == s3://* ]]; then
      [[ -z "${STUB_FAIL_UPLOAD:-}" ]] || { echo "upload denied" >&2; exit 1; }
      cp "$src" "$STUB_STORE/$(basename "$dst")"
    else cp "$STUB_STORE/$(basename "$src")" "$dst"; fi ;;
  ls) for f in "$STUB_STORE"/*; do [[ -e "$f" ]] && echo "2026-01-01 00:00:00 10 $(basename "$f")"; done ;;
  rm) rm -f "$STUB_STORE/$(basename "${@: -1}")" ;;
esac
exit 0
"""
MAIL = """#!/usr/bin/env bash
echo "mail $*" >> "$STUB_LOG"
cat >> "$STUB_DIR/mail-body"
"""


@pytest.fixture
def env(tmp_path):
    bindir, store, stack = tmp_path / "bin", tmp_path / "store", tmp_path / "stack"
    for d in (bindir, store, stack):
        d.mkdir()
    for name, body in (("docker", DOCKER), ("age", AGE), ("aws", AWS), ("mail", MAIL)):
        (bindir / name).write_text(body)
        (bindir / name).chmod(0o755)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        info = tarfile.TarInfo("a.txt")
        t.addfile(info, io.BytesIO(b""))
    (tmp_path / "uploads.tar").write_bytes(buf.getvalue())
    (tmp_path / "identity.txt").write_text("synthetic-identity")
    return {
        **os.environ,
        "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
        "TMPDIR": str(tmp_path),
        "AIAD_STACK_DIR": str(stack),
        "STUB_LOG": str(tmp_path / "log"),
        "STUB_DIR": str(tmp_path),
        "STUB_STORE": str(store),
        "STUB_TAR": str(tmp_path / "uploads.tar"),
        "STUB_RECIPIENT": RECIPIENT,
        "BACKUP_TARGET_URL": "s3://bucket/aiad",
        "BACKUP_ACCESS_KEY_ID": "synthetic-key-id",
        "BACKUP_SECRET_ACCESS_KEY": "synthetic-secret",
        "BACKUP_ENCRYPTION_KEY": RECIPIENT,
        "BACKUP_ALERT_EMAIL": "it-ops@example.invalid",
        "BACKUP_IDENTITY_FILE": str(tmp_path / "identity.txt"),
    }


def run(script, env, *args):
    return subprocess.run([BASH, str(DEPLOY / script), *args], env=env, capture_output=True, text=True)


def store_of(env):
    return sorted(p.name for p in Path(env["STUB_STORE"]).iterdir())


@pytest.mark.req("REQ-061")
def test_req_061_backup_uploads_only_encrypted_files(env, tmp_path):
    result = run("backup.sh", env)
    assert result.returncode == 0, result.stderr
    stamp = f"{date.today():%Y%m%d}"
    assert store_of(env) == [f"aiad-{stamp}-db.dump.age", f"aiad-{stamp}-uploads.tar.age"]
    for f in Path(env["STUB_STORE"]).iterdir():
        assert f.read_bytes().startswith(b"ENC:")

    assert not list(tmp_path.glob("tmp*")), "work directory removed"
    log = Path(env["STUB_LOG"]).read_text()
    assert "pg_dump -Fc" in log and "-U aiad_owner" in log
    assert "mail" not in log
    assert "synthetic-secret" not in log


@pytest.mark.req("REQ-061")
def test_req_061_backup_rejects_missing_encryption_key(env):
    del env["BACKUP_ENCRYPTION_KEY"]
    result = run("backup.sh", env)
    assert result.returncode != 0
    assert store_of(env) == []


@pytest.mark.req("REQ-063")
def test_req_063_failed_upload_exits_non_zero_and_alerts(env):
    env["STUB_FAIL_UPLOAD"] = "1"
    result = run("backup.sh", env)
    assert result.returncode != 0
    log = Path(env["STUB_LOG"]).read_text()
    assert "mail -s" in log and "it-ops@example.invalid" in log
    assert 'step "upload"' in Path(env["STUB_DIR"], "mail-body").read_text()
    assert "synthetic-secret" not in result.stderr


@pytest.mark.req("REQ-061")
def test_req_061_retention_keeps_14_daily_and_8_weekly(env):
    today = date(2026, 12, 9)
    days = [today - timedelta(days=i) for i in range(1, 31)] + [today - timedelta(days=i) for i in range(31, 100, 7)]
    for d in days:
        for kind in ("db.dump", "uploads.tar"):
            Path(env["STUB_STORE"], f"aiad-{d:%Y%m%d}-{kind}.age").write_text("x")
    env["BACKUP_DATE"] = f"{today:%Y%m%d}"
    assert run("backup.sh", env).returncode == 0
    kept = sorted({n.split("-")[1] for n in store_of(env)})
    all_dates = sorted({f"{d:%Y%m%d}" for d in days} | {f"{today:%Y%m%d}"}, reverse=True)
    daily = all_dates[:14]
    weekly = [d for d in all_dates if date(int(d[:4]), int(d[4:6]), int(d[6:])).isoweekday() == 7][:8]
    assert kept == sorted(set(daily) | set(weekly))
    assert len([d for d in kept if d in weekly]) == 8
    assert len(store_of(env)) == 2 * len(kept), "db and uploads files are removed together"


@pytest.mark.req("REQ-061")
def test_req_061_restore_reports_duration_and_removes_project(env):
    for kind in ("db.dump", "uploads.tar"):
        Path(env["STUB_STORE"], f"aiad-20261208-{kind}.age").write_bytes(b"ENC:" + PLAIN_DUMP.encode())
    result = run("restore.sh", env, "20261208")
    assert result.returncode == 0, result.stderr
    assert '"durationSeconds":' in result.stdout and '"tables":12' in result.stdout
    assert Path(env["STUB_DIR"], "restored").read_text() == PLAIN_DUMP
    log = Path(env["STUB_LOG"]).read_text()
    assert "compose -p aiad-restore up -d --wait db" in log
    assert "compose -p aiad-restore down -v" in log


@pytest.mark.req("REQ-061")
def test_req_061_restore_refuses_while_dev_runs(env):
    env["STUB_DEV_RUNNING"] = "cid-dev"
    result = run("restore.sh", env, "20261208")
    assert result.returncode == 3
    assert "aiad-restore up" not in Path(env["STUB_LOG"]).read_text()


@pytest.mark.req("REQ-061")
@pytest.mark.parametrize("arg", ["", "latest", "2026120; rm", "202612081"])
def test_req_061_restore_validates_input(env, arg):
    assert run("restore.sh", env, arg).returncode == 2
