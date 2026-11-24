"""SQLAlchemy model of the `raw` landing table (migration 0004)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from aiad.model.app import TZ, Base
from aiad.model.core import _id, _tenant


class Record(Base):
    __tablename__ = "record"
    __table_args__ = (
        UniqueConstraint("tenant_id", "source", "entity", "source_id"),
        {"schema": "raw"},
    )

    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[str] = _tenant()
    source: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(Text)
    entity: Mapped[str] = mapped_column(Text)
    payload: Mapped[Any] = mapped_column(JSONB)
    payload_hash: Mapped[str] = mapped_column(Text)
    synced_at: Mapped[datetime] = mapped_column(TZ, server_default=text("now()"))
