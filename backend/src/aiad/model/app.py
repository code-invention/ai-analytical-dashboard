"""SQLAlchemy models of the `app` tenancy tables (migration 0002, architecture 3.1)."""

import uuid
from datetime import datetime

from sqlalchemy import (
    ARRAY,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    LargeBinary,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

TZ = DateTime(timezone=True)


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenant"
    __table_args__ = {"schema": "app"}

    tenant_id: Mapped[str] = mapped_column(Text, primary_key=True)
    display_name: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)  # onboarding | live
    is_eval: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    # Opaque path segment of the webhook URL (AIAD-200); not a secret.
    webhook_key: Mapped[str] = mapped_column(
        Text, server_default=text("replace(gen_random_uuid()::text, '-', '')")
    )


class TenantGroupMap(Base):
    __tablename__ = "tenant_group_map"
    __table_args__ = {"schema": "app"}

    tenant_id: Mapped[str] = mapped_column(ForeignKey("app.tenant.tenant_id"), primary_key=True)
    group_object_id: Mapped[str] = mapped_column(Text, primary_key=True)
    role: Mapped[str] = mapped_column(Text, primary_key=True)  # management | admin


class UserAccount(Base):
    __tablename__ = "user_account"
    __table_args__ = (
        UniqueConstraint("tenant_id", "entra_object_id"),
        UniqueConstraint("tenant_id", "user_id"),
        {"schema": "app"},
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    tenant_id: Mapped[str] = mapped_column(ForeignKey("app.tenant.tenant_id"))
    entra_object_id: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    roles: Mapped[list[str]] = mapped_column(ARRAY(Text))
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    last_login_at: Mapped[datetime | None] = mapped_column(TZ)


class WebSession(Base):
    __tablename__ = "web_session"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["app.user_account.tenant_id", "app.user_account.user_id"],
            ondelete="CASCADE",
        ),
        {"schema": "app"},
    )

    session_hash: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)  # SHA-256
    tenant_id: Mapped[str] = mapped_column(Text)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(TZ)


class OnboardingChecklist(Base):
    __tablename__ = "onboarding_checklist"
    __table_args__ = {"schema": "app"}

    tenant_id: Mapped[str] = mapped_column(ForeignKey("app.tenant.tenant_id"), primary_key=True)
    contact_name: Mapped[str] = mapped_column(Text, server_default="")
    contact_email: Mapped[str] = mapped_column(Text, server_default="")
    planned_sources: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    excluded_pages_reviewed: Mapped[bool] = mapped_column(server_default=text("false"))
    completed_at: Mapped[datetime | None] = mapped_column(TZ)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
