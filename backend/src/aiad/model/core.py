"""SQLAlchemy models of the `core` people, time and finance tables (migration 0003)."""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Numeric, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from aiad.model.app import Base

SCHEMA = {"schema": "core"}


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )


def _tenant() -> Mapped[str]:
    return mapped_column(ForeignKey("app.tenant.tenant_id"))


def _fk(column: str, parent: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["tenant_id", column], [f"core.{parent}.tenant_id", f"core.{parent}.id"]
    )


def _source_key() -> UniqueConstraint:
    return UniqueConstraint("tenant_id", "source", "source_id")


class Client(Base):
    __tablename__ = "client"
    __table_args__ = (UniqueConstraint("tenant_id", "id"), _source_key(), SCHEMA)

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(server_default=text("true"))


class Project(Base):
    __tablename__ = "project"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        _source_key(),
        _fk("client_id", "client"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    client_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    name: Mapped[str] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(Text)
    billable: Mapped[bool] = mapped_column(server_default=text("true"))
    start_date: Mapped[date | None]
    end_date: Mapped[date | None]


class Task(Base):
    __tablename__ = "task"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        _source_key(),
        _fk("project_id", "project"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    name: Mapped[str] = mapped_column(Text)
    billable: Mapped[bool] = mapped_column(server_default=text("true"))


class Person(Base):
    __tablename__ = "person"
    __table_args__ = (UniqueConstraint("tenant_id", "id"), SCHEMA)

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    name: Mapped[str] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(server_default=text("true"))


class PersonIdentity(Base):
    __tablename__ = "person_identity"
    __table_args__ = (
        UniqueConstraint("tenant_id", "source", "external_id"),
        _fk("person_id", "person"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    source: Mapped[str] = mapped_column(Text)
    external_id: Mapped[str] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    manual_override: Mapped[bool] = mapped_column(server_default=text("false"))


class Team(Base):
    __tablename__ = "team"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "name"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    name: Mapped[str] = mapped_column(Text)


class TeamMember(Base):
    __tablename__ = "team_member"
    __table_args__ = (_fk("team_id", "team"), _fk("person_id", "person"), SCHEMA)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("app.tenant.tenant_id"), primary_key=True)
    team_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)


class EmploymentContract(Base):
    __tablename__ = "employment_contract"
    __table_args__ = (_source_key(), _fk("person_id", "person"), SCHEMA)

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    valid_from: Mapped[date]
    valid_to: Mapped[date | None]
    weekly_target_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2))


class Absence(Base):
    """Dates only; the absence type is never stored (REQ-077)."""

    __tablename__ = "absence"
    __table_args__ = (_source_key(), _fk("person_id", "person"), SCHEMA)

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    starts_on: Mapped[date]
    ends_on: Mapped[date]


class TimeEntry(Base):
    """No description: it is fetched live (REQ-077)."""

    __tablename__ = "time_entry"
    __table_args__ = (
        _source_key(),
        _fk("person_id", "person"),
        _fk("project_id", "project"),
        _fk("task_id", "task"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    task_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    entry_date: Mapped[date]
    hours: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    billable: Mapped[bool]


class Budget(Base):
    __tablename__ = "budget"
    __table_args__ = (_source_key(), _fk("project_id", "project"), SCHEMA)

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    budget_hours: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    budget_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(Text, server_default=text("'EUR'"))


class Invoice(Base):
    __tablename__ = "invoice"
    __table_args__ = (
        _source_key(),
        _fk("client_id", "client"),
        _fk("project_id", "project"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    client_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    invoice_date: Mapped[date]
    due_date: Mapped[date | None]
    status: Mapped[str | None] = mapped_column(Text)
    net_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(Text, server_default=text("'EUR'"))


class PlannedBilling(Base):
    __tablename__ = "planned_billing"
    __table_args__ = (_source_key(), _fk("project_id", "project"), SCHEMA)

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    period_month: Mapped[date]
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(Text, server_default=text("'EUR'"))


class InternalCostRate(Base):
    """Internal hourly cost, readable by Management only (REQ-053)."""

    __tablename__ = "internal_cost_rate"
    __table_args__ = (
        UniqueConstraint("tenant_id", "person_id", "valid_from"),
        _fk("person_id", "person"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    valid_from: Mapped[date]
    valid_to: Mapped[date | None]
    hourly_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(Text, server_default=text("'EUR'"))
