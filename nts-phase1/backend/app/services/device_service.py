from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Experiment, NetworkDevice
from app.models.experiment import EDITABLE_STATES
from app.schemas.network_device import AuthorizeRequest, DeviceCreate, DeviceUpdate
from app.services import audit_service


def list_devices(db: Session) -> list[NetworkDevice]:
    return list(db.scalars(select(NetworkDevice).order_by(NetworkDevice.name)))


def get_device(db: Session, device_id: str) -> NetworkDevice:
    dev = db.get(NetworkDevice, device_id)
    if dev is None:
        raise NotFoundError("Network device not found", code="device_not_found")
    return dev


def _check_unique(db: Session, name: str, ip: str, exclude_id: str | None = None) -> None:
    for column, value, label in ((NetworkDevice.name, name, "name"), (NetworkDevice.ip_address, ip, "IP address")):
        stmt = select(NetworkDevice.id).where(column == value)
        if exclude_id:
            stmt = stmt.where(NetworkDevice.id != exclude_id)
        if db.scalar(stmt) is not None:
            raise ConflictError(f"A device with this {label} already exists", code="duplicate_device_field")


def create_device(db: Session, data: DeviceCreate) -> NetworkDevice:
    """New devices are always created *unauthorized*; authorization is a separate explicit step."""
    _check_unique(db, data.name, data.ip_address)
    dev = NetworkDevice(**data.model_dump(), authorization_status="unauthorized")
    db.add(dev)
    db.flush()
    audit_service.record(db, "device.created", "device", dev.id, f"Device {dev.name} ({dev.ip_address}) added; not authorized")
    return dev


def update_device(db: Session, device_id: str, data: DeviceUpdate, engine=None) -> NetworkDevice:
    dev = get_device(db, device_id)
    _check_unique(db, data.name, data.ip_address, exclude_id=device_id)
    ip_changed = data.ip_address != dev.ip_address
    if ip_changed and _running_experiments_for(db, device_id):
        raise ConflictError("Device is the destination of a running experiment; stop it before changing its IP", code="device_in_use")
    for k, v in data.model_dump().items():
        setattr(dev, k, v)
    if ip_changed and dev.authorization_status == "authorized":
        # Authorization is bound to a specific address: a new IP must be re-authorized.
        dev.authorization_status = "unauthorized"
        dev.authorized_at = None
        dev.authorized_by = None
        dev.is_default_destination = False
        audit_service.record(
            db, "device.authorization_reset", "device", dev.id,
            f"IP of {dev.name} changed to {dev.ip_address}; authorization reset",
        )
    db.flush()
    audit_service.record(db, "device.updated", "device", dev.id, f"Device {dev.name} updated")
    return dev


def _running_experiments_for(db: Session, device_id: str) -> list[Experiment]:
    return list(db.scalars(select(Experiment).where(Experiment.device_id == device_id, Experiment.status == "simulated")))


def delete_device(db: Session, device_id: str) -> None:
    dev = get_device(db, device_id)
    blocking = list(
        db.scalars(
            select(Experiment).where(
                Experiment.device_id == device_id, Experiment.status.in_(EDITABLE_STATES + ("simulated",))
            )
        )
    )
    if blocking:
        raise ConflictError(
            f"Device is the destination of experiment '{blocking[0].name}'. Change or delete that experiment first.",
            code="device_in_use",
        )
    # Completed/cancelled experiments keep a destination snapshot; unlink them.
    db.execute(update(Experiment).where(Experiment.device_id == device_id).values(device_id=None))
    name = dev.name
    db.delete(dev)
    audit_service.record(db, "device.deleted", "device", device_id, f"Device {name} deleted")


def authorize_device(db: Session, device_id: str, req: AuthorizeRequest, actor: str = "admin") -> NetworkDevice:
    dev = get_device(db, device_id)
    dev.authorization_status = "authorized"
    dev.authorized_at = datetime.now(timezone.utc)
    dev.authorized_by = actor
    dev.revoked_at = None
    db.flush()
    audit_service.record(
        db, "device.authorized", "device", dev.id,
        f"Device {dev.name} ({dev.ip_address}) authorized as experiment destination",
        {"acknowledged_path_not_verified": req.acknowledge_path_not_verified},
    )
    return dev


def revoke_device(db: Session, device_id: str, engine=None) -> NetworkDevice:
    dev = get_device(db, device_id)
    if dev.authorization_status != "authorized":
        raise ConflictError("Device is not currently authorized", code="not_authorized")
    dev.authorization_status = "revoked"
    dev.revoked_at = datetime.now(timezone.utc)
    dev.is_default_destination = False
    db.flush()
    audit_service.record(db, "device.revoked", "device", dev.id, f"Authorization for {dev.name} revoked")
    # Any running simulation targeting this device is stopped immediately.
    if engine is not None:
        for exp in _running_experiments_for(db, device_id):
            engine.stop_run(db, exp.id, reason="destination authorization revoked")
    return dev


def set_default(db: Session, device_id: str) -> NetworkDevice:
    dev = get_device(db, device_id)
    if dev.authorization_status != "authorized":
        raise ConflictError("Only an authorized device can be the default destination", code="not_authorized")
    for other in db.scalars(select(NetworkDevice).where(NetworkDevice.is_default_destination.is_(True))):
        other.is_default_destination = False
    dev.is_default_destination = True
    db.flush()
    audit_service.record(db, "device.default_set", "device", dev.id, f"{dev.name} set as default destination")
    return dev
