from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

SOURCE_LABEL = "SIMULATED"
SOURCE_NOTE = (
    "SIMULATED metrics produced by the internal logical simulation. They are NOT measurements of "
    "real network traffic and are not Cisco SNA telemetry."
)


class TrafficPoint(BaseModel):
    t: datetime
    pps: float
    bps: float
    flows: int


class ProtocolShare(BaseModel):
    protocol: str
    packets: int


class HostActivity(BaseModel):
    hostname: str
    packets: int
    bytes: int


class TimelineEntry(BaseModel):
    id: str
    name: str
    scenario_id: str | None
    status: str
    started_at: datetime | None
    ended_at: datetime | None
    duration_seconds: int


class TrafficAnalytics(BaseModel):
    source: str = SOURCE_LABEL
    note: str = SOURCE_NOTE
    points: list[TrafficPoint]
    protocol_distribution: list[ProtocolShare]
    host_activity: list[HostActivity]
    timeline: list[TimelineEntry]
    running_experiments: int


class SystemEvent(BaseModel):
    id: int
    timestamp: datetime
    event_type: str
    message: str


class OverviewAnalytics(BaseModel):
    source: str = SOURCE_LABEL
    note: str = SOURCE_NOTE
    total_hosts: int
    active_hosts: int
    configured_devices: int
    authorized_devices: int
    running_experiments: int
    total_experiments: int
    total_simulated_packets: int
    current_pps: float
    current_bps: float
    current_flows: int
    real_traffic_engine: bool = False
    recent_events: list[SystemEvent]
    active_experiments: list[dict]
    recent_completed: list[dict]
