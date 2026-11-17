from __future__ import annotations

import ipaddress
import math
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import AppMeta, Experiment, Host
from app.models.experiment import EDITABLE_STATES
from app.schemas.host import (
    HOST_CATEGORIES,
    OPERATING_SYSTEMS,
    TRAFFIC_PROFILES,
    HostCreate,
    HostUpdate,
)
from app.services import audit_service

SEED_MARKER = "hosts_seeded"
_NAMESPACE = uuid.UUID("6f1c8a52-3d0e-4b57-9a31-1b2f5c7e9d40")


def generate_default_hosts(subnet: str, count: int) -> list[Host]:
    """Deterministically generate logical host identities inside ``subnet``.

    Addresses start at .11 of the subnet; MACs use the locally administered prefix
    02:4E:54 ("NTS"). Identical inputs always yield identical hostnames/IP/MAC/UUID.
    """
    net = ipaddress.IPv4Network(subnet, strict=False)
    base = int(net.network_address) + 10
    hosts: list[Host] = []
    for i in range(1, count + 1):
        ip = ipaddress.IPv4Address(base + i)
        if ip not in net or ip == net.broadcast_address:
            break
        hostname = f"NTS-HOST-{i:03d}"
        mac = f"02:4E:54:00:{(i >> 8) & 0xFF:02X}:{i & 0xFF:02X}"
        hosts.append(
            Host(
                id=str(uuid.uuid5(_NAMESPACE, hostname)),
                hostname=hostname,
                ip_address=str(ip),
                mac_address=mac,
                operating_system=OPERATING_SYSTEMS[(i - 1) % len(OPERATING_SYSTEMS)],
                category=HOST_CATEGORIES[(i * 7 - 1) % len(HOST_CATEGORIES)],
                status="enabled",
                traffic_profile=TRAFFIC_PROFILES[(i * 5 - 1) % len(TRAFFIC_PROFILES)],
            )
        )
    return hosts


def seed_default_hosts(db: Session, subnet: str, count: int) -> int:
    """Seed once; never re-seed after the marker is stored (so deleted hosts stay deleted)."""
    if db.get(AppMeta, SEED_MARKER) is not None:
        return 0
    created = 0
    if db.scalar(select(func.count()).select_from(Host)) == 0:
        hosts = generate_default_hosts(subnet, count)
        db.add_all(hosts)
        created = len(hosts)
        audit_service.record(db, "hosts.seeded", "host", None, f"Initialized {created} logical host identities in {subnet}")
    db.add(AppMeta(key=SEED_MARKER, value="1"))
    return created


def list_hosts(
    db: Session,
    *,
    page: int,
    page_size: int,
    search: str | None,
    status: str | None,
    os_name: str | None,
) -> tuple[list[Host], int]:
    stmt = select(Host)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(Host.hostname.ilike(like), Host.ip_address.ilike(like), Host.mac_address.ilike(like))
        )
    if status:
        stmt = stmt.where(Host.status == status)
    if os_name:
        stmt = stmt.where(Host.operating_system == os_name)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.order_by(Host.hostname).offset((page - 1) * page_size).limit(page_size)
    return list(db.scalars(stmt)), total


def pages_for(total: int, page_size: int) -> int:
    return max(1, math.ceil(total / page_size))


def get_host(db: Session, host_id: str) -> Host:
    host = db.get(Host, host_id)
    if host is None:
        raise NotFoundError("Host not found", code="host_not_found")
    return host


def _check_unique(db: Session, data: HostCreate | HostUpdate, exclude_id: str | None = None) -> None:
    for column, value, label in (
        (Host.ip_address, data.ip_address, "IP address"),
        (Host.mac_address, data.mac_address, "MAC address"),
        (Host.hostname, data.hostname, "Hostname"),
    ):
        stmt = select(Host.id).where(column == value)
        if exclude_id:
            stmt = stmt.where(Host.id != exclude_id)
        if db.scalar(stmt) is not None:
            raise ConflictError(f"{label} {value} already exists in the simulated inventory", code="duplicate_host_field")


def create_host(db: Session, data: HostCreate) -> Host:
    _check_unique(db, data)
    host = Host(**data.model_dump())
    db.add(host)
    db.flush()
    audit_service.record(db, "host.created", "host", host.id, f"Host {host.hostname} created")
    return host


def update_host(db: Session, host_id: str, data: HostUpdate) -> Host:
    host = get_host(db, host_id)
    _check_unique(db, data, exclude_id=host_id)
    if data.status == "disabled" and host.status != "disabled":
        _ensure_not_in_active_use(db, [host_id])
    for k, v in data.model_dump().items():
        setattr(host, k, v)
    db.flush()
    audit_service.record(db, "host.updated", "host", host.id, f"Host {host.hostname} updated")
    return host


def _experiments_using(db: Session, host_ids: list[str], states: tuple[str, ...]) -> list[Experiment]:
    wanted = set(host_ids)
    exps = db.scalars(select(Experiment).where(Experiment.status.in_(states)))
    return [e for e in exps if wanted & set(e.host_ids or [])]


def _ensure_not_in_active_use(db: Session, host_ids: list[str]) -> None:
    running = _experiments_using(db, host_ids, ("simulated",))
    if running:
        raise ConflictError(
            f"Host is used by running experiment '{running[0].name}'. Stop it first.", code="host_in_use"
        )


def delete_host(db: Session, host_id: str) -> None:
    host = get_host(db, host_id)
    in_use = _experiments_using(db, [host_id], EDITABLE_STATES + ("simulated",))
    if in_use:
        raise ConflictError(
            f"Host {host.hostname} is selected by experiment '{in_use[0].name}'. Remove it from the experiment first.",
            code="host_in_use",
        )
    name = host.hostname
    db.delete(host)
    audit_service.record(db, "host.deleted", "host", host_id, f"Host {name} deleted")


def bulk_set_status(db: Session, ids: list[str], action: str) -> tuple[int, list[str]]:
    target = "enabled" if action == "enable" else "disabled"
    hosts = list(db.scalars(select(Host).where(Host.id.in_(ids))))
    skipped = [i for i in ids if i not in {h.id for h in hosts}]
    updated = 0
    blocked_ids: set[str] = set()
    if target == "disabled":
        for exp in _experiments_using(db, ids, ("simulated",)):
            blocked_ids |= set(exp.host_ids or [])
    for h in hosts:
        if h.id in blocked_ids:
            skipped.append(h.id)
            continue
        if h.status != target:
            h.status = target
            updated += 1
    audit_service.record(db, "host.bulk_status", "host", None, f"Bulk {action}: {updated} host(s) updated", {"ids": ids})
    return updated, skipped
