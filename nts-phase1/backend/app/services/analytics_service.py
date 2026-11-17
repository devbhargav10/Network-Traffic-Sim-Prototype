from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Experiment, Host, NetworkDevice
from app.schemas.analytics import (
    HostActivity,
    OverviewAnalytics,
    ProtocolShare,
    SystemEvent,
    TimelineEntry,
    TrafficAnalytics,
    TrafficPoint,
)
from app.services import audit_service
from app.services.simulation_engine import SimulationEngine


def _brief(e: Experiment) -> dict:
    return {
        "id": e.id,
        "name": e.name,
        "scenario_id": e.scenario_id,
        "status": e.status,
        "duration_seconds": e.duration_seconds,
        "simulated_packets": e.simulated_packets,
        "started_at": e.started_at.isoformat() if e.started_at else None,
        "ended_at": e.ended_at.isoformat() if e.ended_at else None,
    }


def overview(db: Session, engine: SimulationEngine) -> OverviewAnalytics:
    total_hosts = db.scalar(select(func.count()).select_from(Host)) or 0
    active_hosts = db.scalar(select(func.count()).select_from(Host).where(Host.status == "enabled")) or 0
    devices = db.scalar(select(func.count()).select_from(NetworkDevice)) or 0
    authorized = (
        db.scalar(select(func.count()).select_from(NetworkDevice).where(NetworkDevice.authorization_status == "authorized"))
        or 0
    )
    total_exp = db.scalar(select(func.count()).select_from(Experiment)) or 0
    packets = db.scalar(select(func.coalesce(func.sum(Experiment.simulated_packets), 0))) or 0
    running = list(db.scalars(select(Experiment).where(Experiment.status == "simulated").order_by(Experiment.started_at.desc())))
    completed = list(
        db.scalars(
            select(Experiment)
            .where(Experiment.status.in_(("completed", "cancelled")))
            .order_by(Experiment.ended_at.desc())
            .limit(5)
        )
    )
    live = engine.last_point
    return OverviewAnalytics(
        total_hosts=total_hosts,
        active_hosts=active_hosts,
        configured_devices=devices,
        authorized_devices=authorized,
        running_experiments=len(running),
        total_experiments=total_exp,
        total_simulated_packets=int(packets),
        current_pps=live["pps"] if running else 0.0,
        current_bps=live["bps"] if running else 0.0,
        current_flows=live["flows"] if running else 0,
        recent_events=[
            SystemEvent(id=e.id, timestamp=e.timestamp, event_type=e.event_type, message=e.message)
            for e in audit_service.recent(db, 10)
        ],
        active_experiments=[_brief(e) for e in running],
        recent_completed=[_brief(e) for e in completed],
    )


def traffic(db: Session, engine: SimulationEngine) -> TrafficAnalytics:
    snap = engine.snapshot()
    exps = list(db.scalars(select(Experiment).where(Experiment.started_at.is_not(None)).order_by(Experiment.started_at.desc()).limit(20)))
    return TrafficAnalytics(
        points=[
            TrafficPoint(t=datetime.fromisoformat(p["t"]), pps=p["pps"], bps=p["bps"], flows=p["flows"])
            for p in engine.history_points()
        ],
        protocol_distribution=[ProtocolShare(**p) for p in snap["protocol_distribution"]],
        host_activity=[HostActivity(**h) for h in snap["host_activity"]],
        timeline=[
            TimelineEntry(
                id=e.id,
                name=e.name,
                scenario_id=e.scenario_id,
                status=e.status,
                started_at=e.started_at,
                ended_at=e.ended_at,
                duration_seconds=e.duration_seconds,
            )
            for e in reversed(exps)
        ],
        running_experiments=snap["running_experiments"],
    )
