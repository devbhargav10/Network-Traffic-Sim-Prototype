from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.host import utcnow

EXPERIMENT_STATES = ("draft", "configured", "ready", "simulated", "completed", "cancelled")
EDITABLE_STATES = ("draft", "configured", "ready")
TERMINAL_STATES = ("completed", "cancelled")


class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(120), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    scenario_id: Mapped[str | None] = mapped_column(ForeignKey("scenarios.id"), nullable=True)
    scenario_config: Mapped[dict] = mapped_column(JSON, default=dict)
    host_ids: Mapped[list] = mapped_column(JSON, default=list)
    device_id: Mapped[str | None] = mapped_column(
        ForeignKey("network_devices.id", ondelete="SET NULL"), nullable=True
    )
    # Destination captured when the simulation starts, so history survives device edits/deletes.
    destination_name_snapshot: Mapped[str | None] = mapped_column(String(80), nullable=True)
    destination_ip_snapshot: Mapped[str | None] = mapped_column(String(15), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=30)
    intensity: Mapped[str] = mapped_column(String(8), default="low")
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)

    simulated_packets: Mapped[int] = mapped_column(Integer, default=0)
    simulated_bytes: Mapped[int] = mapped_column(Integer, default=0)
    stop_reason: Mapped[str | None] = mapped_column(String(120), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
