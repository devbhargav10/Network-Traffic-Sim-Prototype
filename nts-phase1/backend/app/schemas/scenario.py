from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ConfigField(BaseModel):
    key: str
    label: str
    type: str = "int"
    min: int
    max: int
    default: int
    unit: str = ""
    help: str = ""


class ScenarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    protocol: str
    default_config: dict
    config_schema: list[dict]
    max_duration_seconds: int
    safety_classification: str
    requires_service_target: str | None
    enabled: bool
    phase1_mode: str = "logical_simulation"
