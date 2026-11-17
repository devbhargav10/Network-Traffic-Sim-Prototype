from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import NotFoundError, ValidationFailure
from app.models import Scenario


def _f(key: str, label: str, mn: int, mx: int, default: int, unit: str = "", help: str = "") -> dict:
    return {"key": key, "label": label, "type": "int", "min": mn, "max": mx, "default": default, "unit": unit, "help": help}


def scenario_definitions(settings: Settings) -> list[dict]:
    ceil = settings.max_rate_pps_ceiling
    dur = settings.max_experiment_duration_seconds
    hosts = _f("source_host_count", "Source hosts", 1, 50, 5, "hosts", "Number of selected simulated hosts that take part.")

    defs = [
        {
            "id": "icmp-activity",
            "name": "ICMP Activity",
            "description": "ICMP echo request/reply pattern with a controlled burst profile. Rates are bounded by a conservative ceiling; this is never a flood.",
            "protocol": "ICMP",
            "max_duration_seconds": min(300, dur),
            "safety_classification": "benign-bounded",
            "requires_service_target": None,
            "schema": [
                hosts,
                _f("rate_pps", "Steady rate per host", 1, min(20, ceil), 2, "pkt/s"),
                _f("burst_size", "Burst size", 1, 20, 5, "packets"),
                _f("burst_interval_seconds", "Burst interval", 5, 120, 30, "s"),
            ],
        },
        {
            "id": "tcp-connections",
            "name": "TCP Connection Activity",
            "description": "Short and repeated TCP connection patterns (handshake, brief exchange, close).",
            "protocol": "TCP",
            "max_duration_seconds": min(300, dur),
            "safety_classification": "benign-bounded",
            "requires_service_target": None,
            "schema": [
                hosts,
                _f("connections_per_minute", "Connections per host", 1, 120, 20, "conn/min"),
                _f("connection_hold_ms", "Connection hold time", 10, 5000, 250, "ms"),
            ],
        },
        {
            "id": "udp-traffic",
            "name": "UDP Traffic",
            "description": "Controlled UDP datagram patterns with a safe payload-size limit.",
            "protocol": "UDP",
            "max_duration_seconds": min(300, dur),
            "safety_classification": "benign-bounded",
            "requires_service_target": None,
            "schema": [
                hosts,
                _f("rate_pps", "Datagram rate per host", 1, min(50, ceil), 5, "pkt/s"),
                _f("payload_bytes", "Payload size", 16, 1200, 128, "bytes", "Capped at 1200 bytes to avoid fragmentation."),
            ],
        },
        {
            "id": "dns-activity",
            "name": "DNS Activity",
            "description": "Repeated DNS queries against an explicitly authorized lab DNS server.",
            "protocol": "DNS",
            "max_duration_seconds": min(300, dur),
            "safety_classification": "benign-bounded",
            "requires_service_target": "dns",
            "schema": [
                hosts,
                _f("queries_per_minute", "Queries per host", 1, 300, 30, "q/min"),
                _f("unique_names", "Distinct query names", 1, 50, 10, "names"),
            ],
        },
        {
            "id": "http-activity",
            "name": "HTTP Activity",
            "description": "Repeated HTTP requests against an explicitly authorized lab HTTP server.",
            "protocol": "HTTP",
            "max_duration_seconds": min(300, dur),
            "safety_classification": "benign-bounded",
            "requires_service_target": "http",
            "schema": [
                hosts,
                _f("requests_per_minute", "Requests per host", 1, 300, 30, "req/min"),
                _f("distinct_paths", "Distinct paths", 1, 20, 5, "paths"),
            ],
        },
        {
            "id": "port-scan-emulation",
            "name": "Port Scan Emulation",
            "description": "Synthetic reconnaissance event profile. Phase 1 produces logical simulation metrics only; no scanning is implemented.",
            "protocol": "TCP",
            "max_duration_seconds": min(120, dur),
            "safety_classification": "synthetic-only",
            "requires_service_target": None,
            "schema": [
                _f("source_host_count", "Source hosts", 1, 5, 1, "hosts"),
                _f("ports_per_second", "Probe rate", 1, min(25, ceil), 5, "ports/s"),
                _f("port_range_size", "Port range size", 10, 1024, 100, "ports"),
            ],
        },
        {
            "id": "mixed-traffic",
            "name": "Mixed Traffic",
            "description": "Combines several benign traffic profiles into one experiment.",
            "protocol": "Mixed",
            "max_duration_seconds": min(300, dur),
            "safety_classification": "benign-bounded",
            "requires_service_target": None,
            "schema": [
                hosts,
                _f("rate_pps", "Aggregate rate per host", 1, min(50, ceil), 6, "pkt/s"),
                _f("include_icmp", "Include ICMP", 0, 1, 1),
                _f("include_tcp", "Include TCP", 0, 1, 1),
                _f("include_udp", "Include UDP", 0, 1, 1),
                _f("include_dns", "Include DNS", 0, 1, 1),
                _f("include_http", "Include HTTP", 0, 1, 1),
            ],
        },
    ]
    return defs


def seed_scenarios(db: Session, settings: Settings) -> int:
    """Insert missing scenario definitions (existing rows, including their enabled flag, are kept)."""
    existing = {s.id for s in db.scalars(select(Scenario))}
    created = 0
    for d in scenario_definitions(settings):
        if d["id"] in existing:
            continue
        schema = d.pop("schema")
        db.add(
            Scenario(
                default_config={f["key"]: f["default"] for f in schema},
                config_schema=schema,
                enabled=True,
                **d,
            )
        )
        created += 1
    return created


def list_scenarios(db: Session) -> list[Scenario]:
    return list(db.scalars(select(Scenario).order_by(Scenario.name)))


def get_scenario(db: Session, scenario_id: str) -> Scenario:
    sc = db.get(Scenario, scenario_id)
    if sc is None:
        raise NotFoundError("Scenario not found", code="scenario_not_found")
    return sc


def normalize_config(scenario: Scenario, config: dict | None) -> dict:
    """Merge ``config`` over defaults and enforce per-field bounds. Unknown keys are rejected."""
    config = config or {}
    fields = {f["key"]: f for f in scenario.config_schema}
    unknown = sorted(set(config) - set(fields))
    if unknown:
        raise ValidationFailure(f"Unknown scenario setting(s): {', '.join(unknown)}", code="invalid_scenario_config")
    out = dict(scenario.default_config)
    for key, value in config.items():
        f = fields[key]
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationFailure(f"{f['label']} must be a whole number", code="invalid_scenario_config")
        if value < f["min"] or value > f["max"]:
            raise ValidationFailure(
                f"{f['label']} must be between {f['min']} and {f['max']} {f['unit']}".strip(),
                code="invalid_scenario_config",
            )
        out[key] = value
    return out
