"""Email IT Operations when a sync run fails, at most once per connector per hour (REQ-063).

The mail holds tenant, source and error class only: no record content, no error message text, no
credentials (REQ-077). `app.alert_log` (migration 0055) has one row per (tenant, source). A worker
claims the right to send with one atomic upsert, so two workers that fail together send one mail.
A failed send marks the row `failed`; the next failure inside the hour then retries. A send never
raises into the sync run.
"""

import asyncio
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.tenancy.worker import run_job

logger = structlog.get_logger()
SMTP_TIMEOUT_SECONDS = 15  # per socket operation
SEND_DEADLINE_SECONDS = 30  # the whole send, so a slow server cannot hold the job slot
SUBMISSION_PORT = 587
SMTPS_PORT = 465


@dataclass(frozen=True)
class AlertConfig:
    host: str
    port: int | None
    user: str
    password: str = field(repr=False)  # REQ-070: never in a repr or traceback local
    sender: str
    recipient: str


# The upsert is the claim: the row lock makes a concurrent claim wait, then fail the WHERE.
_CLAIM = text(
    "INSERT INTO app.alert_log (tenant_id, source, error_class) VALUES (:t, :s, :e)"
    " ON CONFLICT (tenant_id, source) DO UPDATE"
    " SET error_class = EXCLUDED.error_class, alerted_at = now(), send_status = 'pending'"
    " WHERE app.alert_log.send_status = 'failed'"
    " OR app.alert_log.alerted_at <= now() - interval '1 hour'"
    " RETURNING 1"
)
_MARK = text("UPDATE app.alert_log SET send_status = :st WHERE tenant_id = :t AND source = :s")

_config: AlertConfig | None = None
_off_logged = False


def alert_config(settings: Settings) -> AlertConfig | None:
    if not (settings.smtp_host and settings.alert_email_to and settings.alert_email_from):
        return None
    return AlertConfig(
        host=settings.smtp_host,
        port=settings.smtp_port,
        user=settings.smtp_user,
        password=settings.smtp_password.get_secret_value(),
        sender=settings.alert_email_from,
        recipient=settings.alert_email_to,
    )


def configure_alerts(config: AlertConfig | None) -> None:
    """Set once at worker start. None turns alerts off."""
    global _config, _off_logged  # noqa: PLW0603
    _config = config
    _off_logged = False


def build_message(config: AlertConfig, tenant_id: str, source: str, error: str) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = f"AIAD sync failed: {tenant_id} / {source}"
    message["From"] = config.sender
    message["To"] = config.recipient
    message.set_content(
        f"A sync run failed.\n\nTenant: {tenant_id}\nSource: {source}\nError class: {error}\n"
    )
    return message


def _send(config: AlertConfig, message: EmailMessage) -> None:
    port = config.port or (SUBMISSION_PORT if config.user else 25)
    context = ssl.create_default_context()
    if port == SMTPS_PORT:  # implicit TLS: the channel is already encrypted, no STARTTLS
        with smtplib.SMTP_SSL(
            config.host, port, timeout=SMTP_TIMEOUT_SECONDS, context=context
        ) as tls_smtp:
            if config.user:
                tls_smtp.login(config.user, config.password)
            tls_smtp.send_message(message)
        return
    with smtplib.SMTP(config.host, port, timeout=SMTP_TIMEOUT_SECONDS) as smtp:
        smtp.ehlo()
        if smtp.has_extn("starttls"):
            smtp.starttls(context=context)
            smtp.ehlo()
        elif config.user:  # never send a login in clear text
            raise smtplib.SMTPNotSupportedError("server offers no STARTTLS")
        if config.user:
            smtp.login(config.user, config.password)
        smtp.send_message(message)


async def notify_failed_sync(engine: AsyncEngine, tenant_id: str, source: str, error: str) -> None:
    """Send the alert unless this connector was alerted in the last hour. Never raises."""
    global _off_logged  # noqa: PLW0603
    config = _config
    if config is None:
        if not _off_logged:
            _off_logged = True
            logger.info("alert_email_not_configured")
        return

    async def claim(session: AsyncSession) -> bool:
        params = {"t": tenant_id, "s": source, "e": error}
        return (await session.execute(_CLAIM, params)).first() is not None

    async def mark(session: AsyncSession, status: str) -> None:
        await session.execute(_MARK, {"t": tenant_id, "s": source, "st": status})

    try:
        if not await run_job(engine, tenant_id, claim):
            return
        status = "sent"
        try:
            message = build_message(config, tenant_id, source, error)
            await asyncio.wait_for(
                asyncio.to_thread(_send, config, message), timeout=SEND_DEADLINE_SECONDS
            )
        except asyncio.CancelledError:
            # Let the cancel through, but free the claim so the next failure can retry.
            await asyncio.shield(
                run_job(engine, tenant_id, lambda session: mark(session, "failed"))
            )
            raise
        except Exception as send_error:  # a mail outage must not touch the run
            status = "failed"
            logger.error("alert_email_failed", error_type=type(send_error).__name__)
        await run_job(engine, tenant_id, lambda session: mark(session, status))
    except Exception as alert_error:
        logger.error("alert_log_failed", error_type=type(alert_error).__name__)
