from __future__ import annotations

from sqlalchemy import JSON, Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text)
    protocol: Mapped[str] = mapped_column(String(24))
    default_config: Mapped[dict] = mapped_column(JSON)
    # List of {key,label,type,min,max,default,unit} used to validate and render config forms.
    config_schema: Mapped[list] = mapped_column(JSON)
    max_duration_seconds: Mapped[int] = mapped_column(Integer)
    safety_classification: Mapped[str] = mapped_column(String(32))
    requires_service_target: Mapped[str | None] = mapped_column(String(16), nullable=True)  # e.g. dns, http
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
