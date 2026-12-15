"""SQLAlchemy models of the sync tables (migration 0008, architecture section 5)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, LargeBinary, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from aiad.model.app import TZ, Base


class Connector(Base):
    __tablename__ = "connector"
    __table_args__ = {"schema": "app"}

    tenant_id: Mapped[str] = mapped_column(ForeignKey("app.tenant.tenant_id"), primary_key=True)
    source: Mapped[str] = mapped_column(Text, primary_key=True)
    enabled: Mapped[bool] = mapped_column(server_default=text("false"))
    config: Mapped[Any] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    filters: Mapped[Any] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=text("now()"))


class SyncCursor(Base):
    __tablename__ = "sync_cursor"
    __table_args__ = {"schema": "app"}

    tenant_id: Mapped[str] = mapped_column(Text, primary_key=True)
    source: Mapped[str] = mapped_column(Text, primary_key=True)
    job_type: Mapped[str] = mapped_column(Text, primary_key=True)  # backfill | incremental
    cursor_value: Mapped[Any] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=text("now()"))


class SyncRun(Base):
    __tablename__ = "sync_run"
    __table_args__ = {"schema": "app"}

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    tenant_id: Mapped[str] = mapped_column(ForeignKey("app.tenant.tenant_id"))
    source: Mapped[str] = mapped_column(Text)
    job_type: Mapped[str] = mapped_column(Text)  # backfill | incremental | reconcile
    started_at: Mapped[datetime] = mapped_column(TZ, server_default=text("now()"))
    ended_at: Mapped[datetime | None] = mapped_column(TZ)
    records_read: Mapped[int] = mapped_column(server_default=text("0"))
    records_written: Mapped[int] = mapped_column(server_default=text("0"))
    records_unchanged: Mapped[int] = mapped_column(server_default=text("0"))
    status: Mapped[str] = mapped_column(Text, server_default=text("'running'"))
    error: Mapped[str | None] = mapped_column(Text)
    counts: Mapped[Any] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))


class SourceBudget(Base):
    __tablename__ = "source_budget"
    __table_args__ = {"schema": "app"}

    tenant_id: Mapped[str] = mapped_column(ForeignKey("app.tenant.tenant_id"), primary_key=True)
    source: Mapped[str] = mapped_column(Text, primary_key=True)
    window_limit: Mapped[int]
    window_seconds: Mapped[int]
    requests_in_window: Mapped[int] = mapped_column(server_default=text("0"))
    remaining: Mapped[int | None]
    throttled_until: Mapped[datetime | None] = mapped_column(TZ)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=text("now()"))


class ConnectorCredential(Base):
    __tablename__ = "connector_credential"
    __table_args__ = {"schema": "app"}

    tenant_id: Mapped[str] = mapped_column(ForeignKey("app.tenant.tenant_id"), primary_key=True)
    source: Mapped[str] = mapped_column(Text, primary_key=True)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=text("now()"))
    kind: Mapped[str] = mapped_column(Text, server_default=text("'api_key'"))


class AlertLog(Base):
    __tablename__ = "alert_log"
    __table_args__ = {"schema": "app"}

    tenant_id: Mapped[str] = mapped_column(ForeignKey("app.tenant.tenant_id"), primary_key=True)
    source: Mapped[str] = mapped_column(Text, primary_key=True)
    alerted_at: Mapped[datetime] = mapped_column(TZ, server_default=text("now()"))
    error_class: Mapped[str] = mapped_column(Text)
    send_status: Mapped[str] = mapped_column(Text, server_default=text("'pending'"))
