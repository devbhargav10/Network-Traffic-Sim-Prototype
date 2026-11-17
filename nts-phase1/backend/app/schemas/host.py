from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validation import normalize_mac, validate_hostname, validate_private_lab_ipv4

HostStatus = Literal["enabled", "disabled"]

OPERATING_SYSTEMS = ["Windows 11", "Windows 10", "Ubuntu 22.04", "macOS 14", "Debian 12", "Windows Server 2022", "RHEL 9"]
HOST_CATEGORIES = ["Workstation", "Server", "Laptop", "IoT Device", "Printer", "Mobile"]
TRAFFIC_PROFILES = ["Web Browsing", "Office Productivity", "File Server", "Database Client", "IoT Telemetry", "Idle"]


class HostBase(BaseModel):
    hostname: str = Field(min_length=1, max_length=63)
    ip_address: str
    mac_address: str
    operating_system: str = Field(min_length=1, max_length=64)
    category: str = Field(min_length=1, max_length=32)
    status: HostStatus = "enabled"
    traffic_profile: str = Field(min_length=1, max_length=48)

    @field_validator("hostname")
    @classmethod
    def _hostname(cls, v: str) -> str:
        return validate_hostname(v)

    @field_validator("ip_address")
    @classmethod
    def _ip(cls, v: str) -> str:
        return validate_private_lab_ipv4(v)

    @field_validator("mac_address")
    @classmethod
    def _mac(cls, v: str) -> str:
        return normalize_mac(v)


class HostCreate(HostBase):
    pass


class HostUpdate(HostBase):
    pass


class HostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    hostname: str
    ip_address: str
    mac_address: str
    operating_system: str
    category: str
    status: str
    traffic_profile: str
    created_at: datetime
    logical_only: bool = True


class HostPage(BaseModel):
    items: list[HostOut]
    total: int
    page: int
    page_size: int
    pages: int


class HostBulkAction(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)
    action: Literal["enable", "disable"]


class HostBulkResult(BaseModel):
    updated: int
    skipped: list[str] = []
    reason: str | None = None


class HostMeta(BaseModel):
    operating_systems: list[str]
    categories: list[str]
    traffic_profiles: list[str]
