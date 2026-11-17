from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, ValidationFailure
from app.models import Experiment, Host, NetworkDevice, Scenario
from app.models.experiment import EDITABLE_STATES
from app.schemas.experiment import ExperimentCreate, ExperimentOut, ExperimentUpdate
from app.services import audit_service, scenario_service
from app.services.simulation_engine import SimulationEngine


def get_experiment(db: Session, exp_id: str) -> Experiment:
    exp = db.get(Experiment, exp_id)
    if exp is None:
        raise NotFoundError("Experiment not found", code="experiment_not_found")
    return exp


def readiness_issues(db: Session, exp: Experiment, settings: Settings) -> tuple[list[str], bool]:
    """Return (issues, is_complete). ``is_complete`` means every required selection is made."""
    issues: list[str] = []
    complete = True
    scenario = db.get(Scenario, exp.scenario_id) if exp.scenario_id else None
    if scenario is None:
        issues.append("Select a scenario")
        complete = False
    elif not scenario.enabled:
        issues.append(f"Scenario '{scenario.name}' is disabled")
    elif exp.duration_seconds > min(scenario.max_duration_seconds, settings.max_experiment_duration_seconds):
        issues.append(f"Duration exceeds the scenario maximum of {scenario.max_duration_seconds}s")

    if not exp.host_ids:
        issues.append("Select at least one simulated host")
        complete = False
    else:
        hosts = list(db.scalars(select(Host).where(Host.id.in_(exp.host_ids))))
        if len(hosts) != len(set(exp.host_ids)):
            issues.append("Some selected hosts no longer exist")
        disabled = [h.hostname for h in hosts if h.status != "enabled"]
        if disabled:
            issues.append(f"{len(disabled)} selected host(s) are disabled")

    dev = db.get(NetworkDevice, exp.device_id) if exp.device_id else None
    if dev is None:
        issues.append("Select an authorized destination device")
        complete = False
    else:
        if dev.authorization_status != "authorized":
            issues.append(f"Destination '{dev.name}' is not authorized (status: {dev.authorization_status})")
        if scenario is not None and scenario.requires_service_target and dev.device_type != "server":
            issues.append(f"{scenario.name} needs a destination of type 'Server' (lab {scenario.requires_service_target.upper()} server)")
    return issues, complete


def derive_status(db: Session, exp: Experiment, settings: Settings) -> list[str]:
    """Recompute draft/configured/ready for editable experiments. Returns readiness issues."""
    issues, complete = readiness_issues(db, exp, settings)
    if exp.status in EDITABLE_STATES:
        exp.status = "draft" if not complete else ("ready" if not issues else "configured")
    return issues


def _validate_refs(db: Session, data: ExperimentCreate | ExperimentUpdate, settings: Settings) -> dict:
    config: dict = {}
    if data.scenario_id:
        scenario = db.get(Scenario, data.scenario_id)
        if scenario is None:
            raise ValidationFailure("Unknown scenario", code="unknown_scenario")
        if not scenario.enabled:
            raise ValidationFailure("Scenario is disabled", code="scenario_disabled")
        config = scenario_service.normalize_config(scenario, data.scenario_config)
        limit = min(scenario.max_duration_seconds, settings.max_experiment_duration_seconds)
        if data.duration_seconds > limit:
            raise ValidationFailure(f"Duration for {scenario.name} may not exceed {limit} seconds", code="duration_exceeded")
    elif data.scenario_config:
        raise ValidationFailure("Select a scenario before setting scenario options", code="invalid_scenario_config")
    if data.host_ids:
        found = set(db.scalars(select(Host.id).where(Host.id.in_(data.host_ids))))
        missing = [h for h in data.host_ids if h not in found]
        if missing:
            raise ValidationFailure(f"Unknown host id(s): {', '.join(missing[:3])}", code="unknown_host")
    if data.device_id and db.get(NetworkDevice, data.device_id) is None:
        raise ValidationFailure("Unknown destination device", code="unknown_device")
    return config


def create_experiment(db: Session, data: ExperimentCreate, settings: Settings) -> Experiment:
    config = _validate_refs(db, data, settings)
    exp = Experiment(
        name=data.name,
        description=data.description,
        scenario_id=data.scenario_id,
        scenario_config=config,
        host_ids=data.host_ids,
        device_id=data.device_id,
        duration_seconds=data.duration_seconds,
        intensity=data.intensity,
        notes=data.notes,
        status="draft",
    )
    db.add(exp)
    db.flush()
    derive_status(db, exp, settings)
    audit_service.record(db, "experiment.created", "experiment", exp.id, f"Experiment '{exp.name}' created ({exp.status})")
    return exp


def update_experiment(db: Session, exp_id: str, data: ExperimentUpdate, settings: Settings) -> Experiment:
    exp = get_experiment(db, exp_id)
    if exp.status not in EDITABLE_STATES:
        raise ConflictError(f"Experiments in state '{exp.status}' cannot be edited", code="experiment_locked")
    config = _validate_refs(db, data, settings)
    exp.name = data.name
    exp.description = data.description
    exp.scenario_id = data.scenario_id
    exp.scenario_config = config
    exp.host_ids = data.host_ids
    exp.device_id = data.device_id
    exp.duration_seconds = data.duration_seconds
    exp.intensity = data.intensity
    exp.notes = data.notes
    db.flush()
    derive_status(db, exp, settings)
    audit_service.record(db, "experiment.updated", "experiment", exp.id, f"Experiment '{exp.name}' updated ({exp.status})")
    return exp


def delete_experiment(db: Session, exp_id: str) -> None:
    exp = get_experiment(db, exp_id)
    if exp.status not in EDITABLE_STATES:
        raise ConflictError(
            "Only draft, configured or ready experiments can be deleted; running and finished experiments are kept as history",
            code="experiment_locked",
        )
    name = exp.name
    db.delete(exp)
    audit_service.record(db, "experiment.deleted", "experiment", exp_id, f"Experiment '{name}' deleted")


def duplicate_experiment(db: Session, exp_id: str, settings: Settings) -> Experiment:
    src = get_experiment(db, exp_id)
    copy = Experiment(
        name=f"{src.name} (copy)"[:120],
        description=src.description,
        scenario_id=src.scenario_id,
        scenario_config=dict(src.scenario_config or {}),
        host_ids=list(src.host_ids or []),
        device_id=src.device_id,
        duration_seconds=src.duration_seconds,
        intensity=src.intensity,
        notes=src.notes,
        status="draft",
    )
    db.add(copy)
    db.flush()
    derive_status(db, copy, settings)
    audit_service.record(db, "experiment.duplicated", "experiment", copy.id, f"Experiment '{src.name}' duplicated")
    return copy


def start_experiment(db: Session, exp_id: str, engine: SimulationEngine, settings: Settings) -> Experiment:
    exp = get_experiment(db, exp_id)
    if exp.status not in EDITABLE_STATES:
        raise ConflictError(f"Experiment is '{exp.status}' and cannot be started", code="invalid_transition")
    issues = derive_status(db, exp, settings)
    if exp.status != "ready":
        raise ConflictError(
            "Experiment is not ready: " + "; ".join(issues), code="experiment_not_ready", extra={"issues": issues}
        )
    scenario = db.get(Scenario, exp.scenario_id)
    dev = db.get(NetworkDevice, exp.device_id)
    hosts_by_id = {h.id: h for h in db.scalars(select(Host).where(Host.id.in_(exp.host_ids)))}
    hosts = [hosts_by_id[i] for i in exp.host_ids if i in hosts_by_id]

    engine.start_run(db, exp, scenario, hosts)
    exp.status = "simulated"
    exp.started_at = datetime.now(timezone.utc)
    exp.ended_at = None
    exp.stop_reason = None
    exp.simulated_packets = 0
    exp.simulated_bytes = 0
    exp.destination_name_snapshot = dev.name
    exp.destination_ip_snapshot = dev.ip_address
    db.flush()
    return exp


def stop_experiment(db: Session, exp_id: str, engine: SimulationEngine) -> Experiment:
    exp = get_experiment(db, exp_id)
    if exp.status != "simulated":
        raise ConflictError(f"Only a running simulation can be stopped (current state: {exp.status})", code="invalid_transition")
    stopped = engine.stop_run(db, exp_id, "stopped by administrator")
    return stopped or exp


def list_experiments(
    db: Session, settings: Settings, *, page: int, page_size: int, status: str | None
) -> tuple[list[Experiment], int]:
    stmt = select(Experiment)
    if status:
        stmt = stmt.where(Experiment.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = list(db.scalars(stmt.order_by(Experiment.created_at.desc()).offset((page - 1) * page_size).limit(page_size)))
    for e in items:
        derive_status(db, e, settings)
    return items, total


def to_out(db: Session, exp: Experiment, settings: Settings, engine: SimulationEngine | None = None) -> ExperimentOut:
    scenario = db.get(Scenario, exp.scenario_id) if exp.scenario_id else None
    dev = db.get(NetworkDevice, exp.device_id) if exp.device_id else None
    issues = readiness_issues(db, exp, settings)[0] if exp.status in EDITABLE_STATES else []
    if exp.status == "simulated" and engine is not None:
        run = engine.runs.get(exp.id)
        elapsed = run.elapsed if run else 0.0
    elif exp.started_at and exp.ended_at:
        # SQLite returns naive datetimes; treat all stored timestamps as UTC before subtracting.
        started = exp.started_at if exp.started_at.tzinfo else exp.started_at.replace(tzinfo=timezone.utc)
        ended = exp.ended_at if exp.ended_at.tzinfo else exp.ended_at.replace(tzinfo=timezone.utc)
        elapsed = max(0.0, min(float(exp.duration_seconds), (ended - started).total_seconds()))
    else:
        elapsed = 0.0
    progress = 1.0 if exp.status == "completed" else min(elapsed / exp.duration_seconds, 1.0) if exp.duration_seconds else 0.0
    return ExperimentOut(
        id=exp.id,
        name=exp.name,
        description=exp.description,
        scenario_id=exp.scenario_id,
        scenario_name=scenario.name if scenario else None,
        scenario_config=exp.scenario_config or {},
        host_ids=exp.host_ids or [],
        host_count=len(exp.host_ids or []),
        device_id=exp.device_id,
        device_name=(dev.name if dev else exp.destination_name_snapshot),
        device_ip=(dev.ip_address if dev else exp.destination_ip_snapshot),
        duration_seconds=exp.duration_seconds,
        intensity=exp.intensity,
        notes=exp.notes,
        status=exp.status,
        readiness_issues=issues,
        simulated_packets=exp.simulated_packets,
        simulated_bytes=exp.simulated_bytes,
        stop_reason=exp.stop_reason,
        elapsed_seconds=round(elapsed, 1),
        progress=round(progress, 3),
        created_at=exp.created_at,
        updated_at=exp.updated_at,
        started_at=exp.started_at,
        ended_at=exp.ended_at,
    )
