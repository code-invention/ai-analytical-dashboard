"""SQLAlchemy models of the `core` tables (migrations 0003, 0004 and 0068)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Computed,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import UserDefinedType

from aiad.model.app import TZ, Base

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
    links: Mapped[dict[str, str] | None] = mapped_column(JSONB(none_as_null=True))
    overview: Mapped[str | None] = mapped_column(Text)
    success_criteria: Mapped[str | None] = mapped_column(Text)
    business_value: Mapped[str | None] = mapped_column(Text)
    team: Mapped[list[dict[str, str | None]] | None] = mapped_column(JSONB(none_as_null=True))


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
    role: Mapped[str | None] = mapped_column(Text)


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


class Vector(UserDefinedType[Any]):
    """pgvector column type with the fixed 1536 dimensions of the embedding model."""

    cache_ok = True

    def get_col_spec(self, **kw: Any) -> str:
        return "vector(1536)"


def _uuid(nullable: bool = False) -> Mapped[Any]:
    return mapped_column(UUID(as_uuid=True), nullable=nullable)


class _SourceRow:
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)


class Company(Base, _SourceRow):
    __tablename__ = "company"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        _source_key(),
        _fk("client_id", "client"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    name: Mapped[str] = mapped_column(Text)
    client_id: Mapped[uuid.UUID | None] = _uuid(True)


class Deal(Base, _SourceRow):
    __tablename__ = "deal"
    __table_args__ = (
        _source_key(),
        _fk("company_id", "company"),
        _fk("owner_id", "person"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    company_id: Mapped[uuid.UUID | None] = _uuid(True)
    owner_id: Mapped[uuid.UUID | None] = _uuid(True)
    name: Mapped[str] = mapped_column(Text)
    pipeline: Mapped[str | None] = mapped_column(Text)
    stage: Mapped[str | None] = mapped_column(Text)
    # The name and the order of the stage in its pipeline, set at run end (migration 0066).
    stage_label: Mapped[str | None] = mapped_column(Text)
    stage_position: Mapped[int | None]
    status: Mapped[str | None] = mapped_column(Text)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(Text, server_default=text("'EUR'"))
    close_date: Mapped[date | None]


class Sprint(Base, _SourceRow):
    __tablename__ = "sprint"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        _source_key(),
        _fk("project_id", "project"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    project_id: Mapped[uuid.UUID | None] = _uuid(True)
    name: Mapped[str] = mapped_column(Text)
    state: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[date | None]
    end_date: Mapped[date | None]


class Issue(Base, _SourceRow):
    """No summary or description: the text lives in document chunks (REQ-077)."""

    __tablename__ = "issue"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        _source_key(),
        _fk("project_id", "project"),
        _fk("sprint_id", "sprint"),
        _fk("assignee_id", "person"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    project_id: Mapped[uuid.UUID | None] = _uuid(True)
    sprint_id: Mapped[uuid.UUID | None] = _uuid(True)
    assignee_id: Mapped[uuid.UUID | None] = _uuid(True)
    issue_key: Mapped[str] = mapped_column(Text)
    issue_type: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    story_points: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    created_at: Mapped[datetime] = mapped_column(TZ)
    resolved_at: Mapped[datetime | None] = mapped_column(TZ)


class WorkItem(Base, _SourceRow):
    """A task of a work tool (Asana, migration 0068). No name, no text and no person: only
    its kind, its completion and its dates (REQ-077, REQ-098)."""

    __tablename__ = "work_item"
    __table_args__ = (UniqueConstraint("tenant_id", "id"), _source_key(), SCHEMA)

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    kind: Mapped[str | None] = mapped_column(Text)
    completed: Mapped[bool] = mapped_column(server_default=text("false"))
    completed_at: Mapped[datetime | None] = mapped_column(TZ)
    created_at: Mapped[datetime | None] = mapped_column(TZ)
    due_date: Mapped[date | None]


class WorkItemProject(Base):
    """A work item can be in several projects."""

    __tablename__ = "work_item_project"
    __table_args__ = (_fk("work_item_id", "work_item"), _fk("project_id", "project"), SCHEMA)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("app.tenant.tenant_id"), primary_key=True)
    work_item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)


class IssueStatusChange(Base, _SourceRow):
    __tablename__ = "issue_status_change"
    __table_args__ = (_source_key(), _fk("issue_id", "issue"), SCHEMA)

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    issue_id: Mapped[uuid.UUID] = _uuid()
    from_status: Mapped[str | None] = mapped_column(Text)
    to_status: Mapped[str] = mapped_column(Text)
    changed_at: Mapped[datetime] = mapped_column(TZ)


class Document(Base, _SourceRow):
    __tablename__ = "document"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        _source_key(),
        _fk("client_id", "client"),
        _fk("project_id", "project"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    title: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    client_id: Mapped[uuid.UUID | None] = _uuid(True)
    project_id: Mapped[uuid.UUID | None] = _uuid(True)
    last_edited_at: Mapped[datetime | None] = mapped_column(TZ)
    content_hash: Mapped[str | None] = mapped_column(Text)


class DocumentChunk(Base, _SourceRow):
    __tablename__ = "document_chunk"
    __table_args__ = (
        _source_key(),
        _fk("document_id", "document"),
        _fk("client_id", "client"),
        _fk("project_id", "project"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    document_id: Mapped[uuid.UUID | None] = _uuid(True)
    chunk_index: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[Any] = mapped_column(Vector(), nullable=True)
    tsv: Mapped[Any] = mapped_column(TSVECTOR, Computed("to_tsvector('simple', content)"))
    client_id: Mapped[uuid.UUID | None] = _uuid(True)
    project_id: Mapped[uuid.UUID | None] = _uuid(True)
    doc_date: Mapped[date | None]


class Dataset(Base):
    __tablename__ = "dataset"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "name"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    name: Mapped[str] = mapped_column(Text)
    mapping: Mapped[Any] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=text("now()"))
    uploaded_at: Mapped[datetime] = mapped_column(TZ, server_default=text("now()"))


class DatasetRow(Base):
    __tablename__ = "dataset_row"
    __table_args__ = (
        UniqueConstraint("tenant_id", "dataset_id", "row_number"),
        _fk("dataset_id", "dataset"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    dataset_id: Mapped[uuid.UUID] = _uuid()
    row_number: Mapped[int]
    data: Mapped[Any] = mapped_column(JSONB)


class SourceRef(Base, _SourceRow):
    """Links an AIAD record to a source record; many-to-many (architecture 3.1)."""

    __tablename__ = "source_ref"
    __table_args__ = (
        UniqueConstraint("tenant_id", "entity_type", "entity_id", "source", "source_id"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    entity_type: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[uuid.UUID] = _uuid()


class LinkSuggestion(Base, _SourceRow):
    __tablename__ = "link_suggestion"
    __table_args__ = (
        UniqueConstraint("tenant_id", "entity_type", "entity_id", "source", "source_id"),
        SCHEMA,
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    entity_type: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[uuid.UUID] = _uuid()
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default=text("'pending'"))
