from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Host(Base):
    """A *logical* simulated host identity. Not a physical endpoint."""

    __tablename__ = "hosts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    hostname: Mapped[str] = mapped_column(String(63), unique=True, index=True)
    ip_address: Mapped[str] = mapped_column(String(15), unique=True, index=True)
    mac_address: Mapped[str] = mapped_column(String(17), unique=True, index=True)
    operating_system: Mapped[str] = mapped_column(String(64), index=True)
    category: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="enabled", index=True)  # enabled | disabled
    traffic_profile: Mapped[str] = mapped_column(String(48))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
