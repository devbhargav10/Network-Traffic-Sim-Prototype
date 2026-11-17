from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Intensity = Literal["low", "medium", "high"]
ExperimentStatus = Literal["draft", "configured", "ready", "simulated", "completed", "cancelled"]


class ExperimentBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=4000)
    scenario_id: str | None = None
    scenario_config: dict = Field(default_factory=dict)
    host_ids: list[str] = Field(default_factory=list, max_length=250)
    device_id: str | None = None
    duration_seconds: int = Field(default=30, ge=1, le=3600)
    intensity: Intensity = "low"
    notes: str = Field(default="", max_length=4000)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Experiment name is required")
        return v

    @field_validator("host_ids")
    @classmethod
    def _unique_hosts(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))

    @field_validator("intensity")
    @classmethod
    def _no_high(cls, v: str) -> str:
        if v == "high":
            raise ValueError(
                "High intensity is disabled until a separately reviewed and bounded traffic engine exists"
            )
        return v


class ExperimentCreate(ExperimentBase):
    pass


class ExperimentUpdate(ExperimentBase):
    pass


class ExperimentOut(BaseModel):
    id: str
    name: str
    description: str
    scenario_id: str | None
    scenario_name: str | None
    scenario_config: dict
    host_ids: list[str]
    host_count: int
    device_id: str | None
    device_name: str | None
    device_ip: str | None
    duration_seconds: int
    intensity: str
    notes: str
    status: str
    # Provenance labelling (spec section 8): logical simulation vs real traffic vs SNA telemetry.
    mode: str = "logical_simulation"
    real_traffic_generated: bool = False
    sna_telemetry_observed: bool = False
    readiness_issues: list[str] = []
    simulated_packets: int
    simulated_bytes: int
    stop_reason: str | None
    elapsed_seconds: float = 0.0
    progress: float = 0.0
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    ended_at: datetime | None


class ExperimentPage(BaseModel):
    items: list[ExperimentOut]
    total: int
    page: int
    page_size: int
    pages: int
