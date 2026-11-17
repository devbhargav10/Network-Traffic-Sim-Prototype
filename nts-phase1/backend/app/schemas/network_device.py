from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.validation import ip_in_subnet_checks, validate_lab_subnet, validate_private_lab_ipv4

DeviceType = Literal["router", "l2_switch", "l3_switch", "firewall", "server", "sna_sensor", "other"]
AuthStatus = Literal["unauthorized", "authorized", "revoked"]

IP_NOTE = (
    "An IP address alone does not prove that traffic will traverse the monitored network. "
    "Confirm the path between the simulated hosts and this device passes a SPAN/NetFlow-enabled "
    "point visible to Cisco Secure Network Analytics."
)


class DeviceBase(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    ip_address: str
    device_type: DeviceType
    network_interface: str | None = Field(default=None, max_length=64)
    description: str = Field(default="", max_length=2000)
    lab_subnet: str | None = None
    role: str = Field(default="", max_length=64)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Device name is required")
        return v

    @field_validator("ip_address")
    @classmethod
    def _ip(cls, v: str) -> str:
        return validate_private_lab_ipv4(v)

    @field_validator("lab_subnet")
    @classmethod
    def _subnet(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return validate_lab_subnet(v)

    @field_validator("network_interface")
    @classmethod
    def _iface(cls, v: str | None) -> str | None:
        return v.strip() or None if v else None

    @model_validator(mode="after")
    def _ip_in_subnet(self) -> "DeviceBase":
        if self.lab_subnet:
            ip_in_subnet_checks(self.ip_address, self.lab_subnet)
        return self


class DeviceCreate(DeviceBase):
    pass


class DeviceUpdate(DeviceBase):
    pass


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    ip_address: str
    device_type: str
    network_interface: str | None
    description: str
    lab_subnet: str | None
    role: str
    authorization_status: str
    authorized_at: datetime | None
    authorized_by: str | None
    revoked_at: datetime | None
    is_default_destination: bool
    created_at: datetime
    updated_at: datetime
    note: str = IP_NOTE


class AuthorizeRequest(BaseModel):
    # Explicit administrator confirmation is required; the UI sends both flags only after
    # the administrator ticks the acknowledgement checkbox.
    confirm: bool
    acknowledge_path_not_verified: bool = False

    @model_validator(mode="after")
    def _must_confirm(self) -> "AuthorizeRequest":
        if not self.confirm:
            raise ValueError("Explicit administrator confirmation is required to authorize a destination")
        if not self.acknowledge_path_not_verified:
            raise ValueError("You must acknowledge that the traffic path to this device is not verified")
        return self


class ReachabilityResult(BaseModel):
    implemented: bool = False
    message: str
