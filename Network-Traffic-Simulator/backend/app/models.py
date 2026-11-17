import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, Integer, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base

def uid(): return str(uuid.uuid4())
def now(): return datetime.now(timezone.utc)

class Host(Base):
    __tablename__ = "hosts"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uid)
    hostname: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    ip_address: Mapped[str] = mapped_column(String(45), unique=True, index=True)
    mac_address: Mapped[str] = mapped_column(String(17), unique=True, index=True)
    operating_system: Mapped[str] = mapped_column(String(40), default="Windows 11")
    category: Mapped[str] = mapped_column(String(40), default="Workstation")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

class Device(Base):
    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(100))
    ip_address: Mapped[str] = mapped_column(String(45), unique=True, index=True)
    device_type: Mapped[str] = mapped_column(String(40))
    role: Mapped[str] = mapped_column(String(60), default="Lab device")
    interface: Mapped[str | None] = mapped_column(String(80), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")
    authorized: Mapped[bool] = mapped_column(Boolean, default=False)
    authorized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

class Scenario(Base):
    __tablename__ = "scenarios"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    protocol: Mapped[str] = mapped_column(String(20))
    safety: Mapped[str] = mapped_column(String(40), default="Internal simulation only")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

class Experiment(Base):
    __tablename__ = "experiments"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    scenario_id: Mapped[str] = mapped_column(ForeignKey("scenarios.id"))
    destination_device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"))
    host_count: Mapped[int] = mapped_column(Integer, default=1)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=60)
    intensity: Mapped[str] = mapped_column(String(20), default="Low")
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    simulated_packets: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
