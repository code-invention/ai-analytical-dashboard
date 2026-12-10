import asyncio
import smtplib
import socketserver
import threading
from collections.abc import Iterator
from email import message_from_string
from email.message import Message
from typing import Any
from unittest.mock import MagicMock

import pytest
import structlog
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.config import Settings
from aiad.sync import alerts
from aiad.sync.alerts import (
    AlertConfig,
    alert_config,
    build_message,
    configure_alerts,
    notify_failed_sync,
)
from aiad.sync.runs import record_run
from aiad.tenancy.worker import run_job
from sync.conftest import OTHER_TENANT, TENANT, role_url

pytestmark = pytest.mark.integration

LOG = "SELECT error_class, send_status FROM app.alert_log WHERE source = :s"


class _Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        server: FakeSmtp = self.server  # type: ignore[assignment]
        self._say("220 fake ready")
        data: list[str] | None = None
        for raw in self.rfile:
            line = raw.decode().rstrip("\r\n")
            if data is not None:
                if line == ".":
                    server.mails.append("\n".join(data))
                    data = None
                    self._say("250 queued")
                else:
                    data.append(line)
            elif line.upper().startswith("DATA"):
                data = []
                self._say("354 go")
            elif line.upper().startswith("QUIT"):
                self._say("221 bye")
                return
            else:
                self._say("250 ok")

    def _say(self, reply: str) -> None:
        self.wfile.write(f"{reply}\r\n".encode())


class FakeSmtp(socketserver.ThreadingTCPServer):
    """A minimal SMTP server that keeps every mail it receives (synthetic, local only)."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.mails: list[str] = []

    @property
    def port(self) -> int:
        return int(self.server_address[1])


@pytest.fixture
def smtp() -> Iterator[FakeSmtp]:
    server = FakeSmtp()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


def _config(port: int) -> AlertConfig:
    return AlertConfig("127.0.0.1", port, "", "", "aiad@example.test", "itops@example.test")


@pytest.fixture(autouse=True)
def _alerts_off() -> Iterator[None]:
    configure_alerts(None)
    yield
    configure_alerts(None)


async def _fail(engine: AsyncEngine, source: str, tenant: str = TENANT) -> None:
    with pytest.raises(RuntimeError):
        async with record_run(engine, tenant, source, "incremental"):
            raise RuntimeError("SYN-RECORD-CONTENT must not be mailed")


async def _log(engine: AsyncEngine, source: str, tenant: str = TENANT) -> list[Any]:
    async def job(session: AsyncSession) -> list[Any]:
        return list((await session.execute(text(LOG), {"s": source})).all())

    return await run_job(engine, tenant, job)


def _parse(raw: str) -> Message:
    return message_from_string(raw)


@pytest.mark.req("REQ-063")
async def test_req063_three_failures_in_an_hour_send_one_email(
    worker_engine: AsyncEngine, source: str, smtp: FakeSmtp
) -> None:
    configure_alerts(_config(smtp.port))
    for _ in range(3):
        await _fail(worker_engine, source)
    assert len(smtp.mails) == 1
    assert await _log(worker_engine, source) == [("RuntimeError", "sent")]


@pytest.mark.req("REQ-063")
async def test_req063_email_holds_tenant_source_and_error_class_only(
    worker_engine: AsyncEngine, source: str, smtp: FakeSmtp
) -> None:
    configure_alerts(_config(smtp.port))
    await _fail(worker_engine, source)
    (raw,) = smtp.mails
    mail = _parse(raw)
    body = str(mail.get_payload())
    assert (mail["To"], mail["From"]) == ("itops@example.test", "aiad@example.test")
    assert TENANT in body and source in body and "RuntimeError" in body
    assert "SYN-RECORD-CONTENT" not in raw  # no message text, no record content


@pytest.mark.req("REQ-063")
async def test_req063_another_connector_and_a_later_hour_are_alerted_again(
    worker_engine: AsyncEngine, source: str, smtp: FakeSmtp, migrated_url: str
) -> None:
    configure_alerts(_config(smtp.port))
    await _fail(worker_engine, source)
    await _fail(worker_engine, f"{source}-b")
    assert len(smtp.mails) == 2
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE app.alert_log SET alerted_at = now() - interval '61 minutes'"
                " WHERE source = :s"
            ),
            {"s": source},
        )
        conn.execute(text("DELETE FROM app.alert_log WHERE source = :s"), {"s": f"{source}-b"})
        conn.execute(text("DELETE FROM app.sync_run WHERE source = :s"), {"s": f"{source}-b"})
    engine.dispose()
    await _fail(worker_engine, source)
    assert len(smtp.mails) == 3


@pytest.mark.req("REQ-063")
async def test_req063_two_workers_failing_together_send_one_email(
    migrated_url: str, source: str, smtp: FakeSmtp
) -> None:
    configure_alerts(_config(smtp.port))
    engines = [
        create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=1) for _ in range(6)
    ]
    try:
        await asyncio.gather(*(notify_failed_sync(e, TENANT, source, "Boom") for e in engines))
        assert len(smtp.mails) == 1
    finally:
        for engine in engines:
            await engine.dispose()


@pytest.mark.req("REQ-063")
async def test_req063_a_mail_outage_never_fails_the_run_and_the_next_failure_retries(
    worker_engine: AsyncEngine, source: str, smtp: FakeSmtp
) -> None:
    configure_alerts(_config(1))  # nothing listens on port 1
    await _fail(worker_engine, source)  # the run still ends with its own error
    assert await _log(worker_engine, source) == [("RuntimeError", "failed")]
    configure_alerts(_config(smtp.port))
    await _fail(worker_engine, source)
    assert len(smtp.mails) == 1
    assert await _log(worker_engine, source) == [("RuntimeError", "sent")]


@pytest.mark.req("REQ-063")
async def test_req063_without_alert_settings_nothing_is_sent_and_it_logs_once(
    worker_engine: AsyncEngine, source: str
) -> None:
    with structlog.testing.capture_logs() as logs:
        await _fail(worker_engine, source)
        await _fail(worker_engine, source)
    assert [e["event"] for e in logs].count("alert_email_not_configured") == 1
    assert await _log(worker_engine, source) == []


@pytest.mark.req("REQ-063")
def test_req063_empty_mail_settings_turn_alerts_off() -> None:
    # Tech Lead decision 2026-12-10: the code ships with mail off.
    assert alert_config(Settings(aiad_env="dev")) is None
    blank = {"smtp_host": "", "smtp_port": "", "alert_email_to": "", "alert_email_from": ""}
    assert alert_config(Settings.model_validate({"aiad_env": "dev", **blank})) is None


@pytest.mark.req("REQ-063")
def test_req063_alert_config_needs_host_and_both_addresses() -> None:
    base: dict[str, Any] = {"aiad_env": "dev", "smtp_host": "mail.example.test", "smtp_port": ""}
    assert alert_config(Settings.model_validate(base)) is None
    full = {**base, "alert_email_to": "itops@example.test", "alert_email_from": "a@example.test"}
    config = alert_config(Settings.model_validate(full))
    assert config is not None and config.port is None and config.host == "mail.example.test"


@pytest.mark.req("REQ-063")
async def test_req063_alert_log_is_tenant_scoped_for_the_worker(
    worker_engine: AsyncEngine, source: str
) -> None:
    claim = text("INSERT INTO app.alert_log (tenant_id, source, error_class) VALUES (:t, :s, 'E')")

    async def other(session: AsyncSession) -> None:
        await session.execute(claim, {"t": OTHER_TENANT, "s": source})

    with pytest.raises(ProgrammingError, match="row-level security"):
        await run_job(worker_engine, TENANT, other)


@pytest.mark.req("REQ-063")
def test_req063_only_the_worker_can_touch_alert_log(migrated_url: str, source: str) -> None:
    engine = create_engine(role_url(migrated_url, "aiad_app"))
    with engine.connect() as conn, pytest.raises(ProgrammingError, match="permission denied"):
        conn.execute(text("SELECT 1 FROM app.alert_log"))
    engine.dispose()


def _cfg(port: int | None, user: str = "") -> AlertConfig:
    return AlertConfig(
        "mail.example.test", port, user, "s3cret-pw", "a@example.test", "i@example.test"
    )


def _mock_smtp(
    monkeypatch: pytest.MonkeyPatch, starttls: bool = True
) -> tuple[MagicMock, MagicMock]:
    plain, ssl_cls = MagicMock(), MagicMock()
    plain.return_value.__enter__.return_value.has_extn.return_value = starttls
    monkeypatch.setattr(smtplib, "SMTP", plain)
    monkeypatch.setattr(smtplib, "SMTP_SSL", ssl_cls)
    return plain, ssl_cls


def _msg(config: AlertConfig) -> Any:
    return build_message(config, TENANT, "src", "Boom")


@pytest.mark.req("REQ-063")
def test_req063_port_465_with_login_uses_implicit_tls_and_never_starttls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plain, ssl_cls = _mock_smtp(monkeypatch)
    config = _cfg(465, "user")
    alerts._send(config, _msg(config))
    conn = ssl_cls.return_value.__enter__.return_value
    conn.starttls.assert_not_called()
    conn.login.assert_called_once_with("user", "s3cret-pw")
    conn.send_message.assert_called_once()
    plain.assert_not_called()


@pytest.mark.req("REQ-063")
@pytest.mark.parametrize("port", [587, None])
def test_req063_submission_port_with_login_starts_tls_then_logs_in(
    monkeypatch: pytest.MonkeyPatch, port: int | None
) -> None:
    plain, _ = _mock_smtp(monkeypatch)
    config = _cfg(port, "user")
    alerts._send(config, _msg(config))
    conn = plain.return_value.__enter__.return_value
    names = [c[0] for c in conn.method_calls if c[0] in ("starttls", "login", "send_message")]
    assert names == ["starttls", "login", "send_message"]
    assert plain.call_args.args[1] == 587


@pytest.mark.req("REQ-063")
def test_req063_without_a_user_there_is_no_login(monkeypatch: pytest.MonkeyPatch) -> None:
    plain, _ = _mock_smtp(monkeypatch, starttls=False)
    config = _cfg(25)
    alerts._send(config, _msg(config))
    conn = plain.return_value.__enter__.return_value
    conn.login.assert_not_called()
    conn.starttls.assert_not_called()
    conn.send_message.assert_called_once()


@pytest.mark.req("REQ-063")
def test_req063_plain_path_uses_starttls_when_the_server_offers_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plain, _ = _mock_smtp(monkeypatch, starttls=True)
    config = _cfg(25)
    alerts._send(config, _msg(config))
    conn = plain.return_value.__enter__.return_value
    conn.starttls.assert_called_once()
    conn.login.assert_not_called()


@pytest.mark.req("REQ-063")
def test_req063_a_login_without_starttls_fails_the_send_and_never_logs_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plain, _ = _mock_smtp(monkeypatch, starttls=False)
    config = _cfg(587, "user")
    with pytest.raises(smtplib.SMTPNotSupportedError):
        alerts._send(config, _msg(config))
    conn = plain.return_value.__enter__.return_value
    conn.login.assert_not_called()
    conn.send_message.assert_not_called()


@pytest.mark.req("REQ-070")
def test_req070_alert_config_repr_hides_the_password() -> None:
    assert "s3cret-pw" not in repr(_cfg(587, "user"))


@pytest.mark.req("REQ-063")
async def test_req063_a_slow_send_is_cut_at_the_deadline_and_the_row_is_failed(
    worker_engine: AsyncEngine, source: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = threading.Event()
    monkeypatch.setattr(alerts, "SEND_DEADLINE_SECONDS", 0.05)
    monkeypatch.setattr(alerts, "_send", lambda *_: release.wait(5))  # fake slow send
    configure_alerts(_cfg(25))
    try:
        await _fail(worker_engine, source)  # the run still ends with its own error
    finally:
        release.set()
    assert await _log(worker_engine, source) == [("RuntimeError", "failed")]


@pytest.mark.req("REQ-063")
async def test_req063_a_cancel_during_the_send_frees_the_claim_and_propagates(
    worker_engine: AsyncEngine, source: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    started, release = threading.Event(), threading.Event()

    def slow(*_: Any) -> None:
        started.set()
        release.wait(5)

    monkeypatch.setattr(alerts, "_send", slow)
    configure_alerts(_cfg(25))
    task = asyncio.create_task(notify_failed_sync(worker_engine, TENANT, source, "Boom"))
    await asyncio.to_thread(started.wait, 5)
    task.cancel()
    try:
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        release.set()
    assert await _log(worker_engine, source) == [("Boom", "failed")]


@pytest.mark.req("REQ-063")
async def test_req063_a_cancelled_run_sends_no_alert(
    worker_engine: AsyncEngine, source: str, smtp: FakeSmtp
) -> None:
    configure_alerts(_config(smtp.port))
    with pytest.raises(asyncio.CancelledError):
        async with record_run(worker_engine, TENANT, source, "incremental"):
            raise asyncio.CancelledError
    assert smtp.mails == []
    assert await _log(worker_engine, source) == []
