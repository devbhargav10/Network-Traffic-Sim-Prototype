from datetime import datetime
from pydantic import BaseModel, Field, IPvAnyAddress, ConfigDict
from typing import Literal

class HostIn(BaseModel):
    hostname: str = Field(min_length=2, max_length=80)
    ip_address: IPvAnyAddress
    mac_address: str = Field(pattern=r"(?i)^([0-9a-f]{2}:){5}[0-9a-f]{2}$")
    operating_system: str = Field(default="Windows 11", max_length=40)
    category: str = Field(default="Workstation", max_length=40)
    enabled: bool = True

class HostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    hostname: str
    ip_address: str
    mac_address: str
    operating_system: str
    category: str
    enabled: bool
    created_at: datetime

class DeviceIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    ip_address: IPvAnyAddress
    device_type: Literal["Router","Layer 2 switch","Layer 3 switch","Firewall","Server","SNA sensor","Other"]
    role: str = Field(default="Lab device", max_length=60)
    interface: str | None = Field(default=None, max_length=80)
    description: str = Field(default="", max_length=1000)

class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    ip_address: str
    device_type: str
    role: str
    interface: str | None
    description: str
    authorized: bool
    authorized_at: datetime | None
    created_at: datetime

class ExperimentIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)
    scenario_id: str
    destination_device_id: str
    host_count: int = Field(ge=1, le=50)
    duration_seconds: int = Field(ge=5, le=3600)
    intensity: Literal["Low","Medium"] = "Low"

class ExperimentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: str
    scenario_id: str
    destination_device_id: str
    host_count: int
    duration_seconds: int
    intensity: str
    status: str
    simulated_packets: int
    created_at: datetime
    updated_at: datetime
