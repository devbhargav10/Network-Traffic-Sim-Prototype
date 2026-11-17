"""Internal logical simulation engine (Phase 1).

IMPORTANT: this engine NEVER touches the network. It only advances in-memory counters
that approximate what a scenario *would* produce. All metrics it publishes are labelled
``SIMULATED``.

``TrafficEngine`` documents the contract a future, separately reviewed real traffic
engine must satisfy: bounded rates, explicit allowlist (authorized devices), duration
limits and a global emergency stop.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from abc import ABC, abstractmethod
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import Database
from app.core.errors import ConflictError
from app.models import Experiment, Host, Scenario
from app.schemas.analytics import SOURCE_LABEL, SOURCE_NOTE
from app.services import audit_service

logger = logging.getLogger("nts.engine")

INTENSITY_MULTIPLIER = {"low": 0.5, "medium": 1.0}
MAX_CONCURRENT_RUNS = 5
AVG_PACKET_BYTES = {"ICMP": 98, "TCP": 140, "UDP": 170, "DNS": 90, "HTTP": 640}


class TrafficEngine(ABC):
    """Contract for any traffic engine (simulated or, in future phases, real)."""

    #: True only for engines that put packets on the wire. Phase 1 is always False.
    real_traffic: bool = False

    @abstractmethod
    def start_run(self, db: Session, exp: Experiment, scenario: Scenario, hosts: list[Host]) -> None: ...

    @abstractmethod
    def stop_run(self, db: Session, experiment_id: str, reason: str) -> Experiment | None: ...

    @abstractmethod
    def emergency_stop(self, db: Session, reason: str) -> int:
        """Immediately stop every run and refuse new starts until reset."""

    @abstractmethod
    def snapshot(self) -> dict:
        """Current metrics, publishable to WebSocket subscribers."""


@dataclass
class RunState:
    experiment_id: str
    name: str
    scenario_id: str
    host_ids: list[str]
    host_names: dict[str, str]
    duration: float
    mult: float
    per_host_pps: float
    protocol_weights: dict[str, float]
    flows_per_host: int
    started: float
    last_tick: float
    elapsed: float = 0.0
    packets: int = 0
    bytes: int = 0
    pps: float = 0.0
    bps: float = 0.0
    flows: int = 0
    packet_remainder: float = 0.0


def _profile(scenario_id: str, cfg: dict) -> tuple[float, dict[str, float], int]:
    """Return (packets/s per host, protocol weights, flows per host) for a scenario config."""
    if scenario_id == "icmp-activity":
        pps = cfg["rate_pps"] + cfg["burst_size"] / max(cfg["burst_interval_seconds"], 1)
        return pps, {"ICMP": 1.0}, 1
    if scenario_id == "tcp-connections":
        cps = cfg["connections_per_minute"] / 60
        return cps * 10, {"TCP": 1.0}, max(1, round(cps * (1 + cfg["connection_hold_ms"] / 1000)))
    if scenario_id == "udp-traffic":
        return float(cfg["rate_pps"]), {"UDP": 1.0}, 1
    if scenario_id == "dns-activity":
        return cfg["queries_per_minute"] / 60 * 2, {"DNS": 1.0}, max(1, round(cfg["queries_per_minute"] / 60 * 2))
    if scenario_id == "http-activity":
        rps = cfg["requests_per_minute"] / 60
        return rps * 12, {"HTTP": 0.8, "TCP": 0.2}, max(1, round(rps * 2))
    if scenario_id == "port-scan-emulation":
        return cfg["ports_per_second"] * 2.0, {"TCP": 1.0}, max(1, cfg["ports_per_second"])
    if scenario_id == "mixed-traffic":
        picked = [p for p in ("icmp", "tcp", "udp", "dns", "http") if cfg.get(f"include_{p}", 0)]
        picked = picked or ["udp"]
        return float(cfg["rate_pps"]), {p.upper(): 1.0 / len(picked) for p in picked}, len(picked) * 2
    return 1.0, {"UDP": 1.0}, 1


class SimulationEngine(TrafficEngine):
    real_traffic = False

    def __init__(
        self,
        db: Database,
        settings: Settings,
        clock: Callable[[], float] = time.monotonic,
        seed: int | None = None,
        max_history: int = 300,
    ) -> None:
        self.db = db
        self.settings = settings
        self.clock = clock
        self.rng = random.Random(seed)
        self.lock = threading.RLock()
        self.runs: dict[str, RunState] = {}
        self.history: deque[dict] = deque(maxlen=max_history)
        self.protocol_totals: Counter[str] = Counter()
        self.host_totals: dict[str, list[int]] = {}
        self.halted = False
        self.halted_reason: str | None = None
        self.last_point: dict = {"pps": 0.0, "bps": 0.0, "flows": 0}

    # ---- lifecycle -------------------------------------------------------------------------
    def start_run(self, db: Session, exp: Experiment, scenario: Scenario, hosts: list[Host]) -> None:
        with self.lock:
            if self.halted:
                raise ConflictError("Emergency stop is active; reset it before starting experiments", code="emergency_stop_active")
            if len(self.runs) >= MAX_CONCURRENT_RUNS:
                raise ConflictError(f"At most {MAX_CONCURRENT_RUNS} simulations may run concurrently", code="too_many_runs")
            cfg = exp.scenario_config
            per_host, weights, flows = _profile(scenario.id, cfg)
            mult = INTENSITY_MULTIPLIER.get(exp.intensity, 0.5)
            per_host = min(per_host * mult, float(self.settings.max_rate_pps_ceiling))
            n = max(1, min(int(cfg.get("source_host_count", len(hosts))), len(hosts)))
            chosen = hosts[:n]
            now = self.clock()
            self.runs[exp.id] = RunState(
                experiment_id=exp.id,
                name=exp.name,
                scenario_id=scenario.id,
                host_ids=[h.id for h in chosen],
                host_names={h.id: h.hostname for h in chosen},
                duration=float(exp.duration_seconds),
                mult=mult,
                per_host_pps=per_host,
                protocol_weights=weights,
                flows_per_host=flows,
                started=now,
                last_tick=now,
            )
        audit_service.record(
            db, "experiment.started", "experiment", exp.id,
            f"Experiment '{exp.name}' started as LOGICAL SIMULATION (no packets sent)",
            {"scenario": scenario.id, "hosts": n, "duration": exp.duration_seconds, "intensity": exp.intensity},
        )

    def _finish(self, db: Session, exp_id: str, status: str, reason: str | None) -> Experiment | None:
        with self.lock:
            run = self.runs.pop(exp_id, None)
        exp = db.get(Experiment, exp_id)
        if exp is None or exp.status != "simulated":
            return exp
        if run is not None:
            exp.simulated_packets = run.packets
            exp.simulated_bytes = run.bytes
        exp.status = status
        exp.ended_at = datetime.now(timezone.utc)
        exp.stop_reason = reason
        db.flush()
        audit_service.record(
            db, f"experiment.{status}", "experiment", exp.id,
            f"Experiment '{exp.name}' {status}" + (f" ({reason})" if reason else ""),
        )
        return exp

    def stop_run(self, db: Session, experiment_id: str, reason: str = "stopped by administrator") -> Experiment | None:
        return self._finish(db, experiment_id, "cancelled", reason)

    def emergency_stop(self, db: Session, reason: str = "emergency stop") -> int:
        with self.lock:
            self.halted = True
            self.halted_reason = reason
            ids = list(self.runs)
        for exp_id in ids:
            self._finish(db, exp_id, "cancelled", reason)
        audit_service.record(db, "engine.emergency_stop", "engine", None, f"EMERGENCY STOP: {len(ids)} run(s) halted ({reason})")
        return len(ids)

    def reset_emergency_stop(self, db: Session) -> None:
        with self.lock:
            self.halted = False
            self.halted_reason = None
        audit_service.record(db, "engine.emergency_stop_reset", "engine", None, "Emergency stop cleared")

    def recover_interrupted(self, db: Session) -> int:
        """Experiments left in ``simulated`` by a previous process cannot still be running."""
        stale = db.query(Experiment).filter(Experiment.status == "simulated").all()
        for e in stale:
            e.status = "cancelled"
            e.ended_at = datetime.now(timezone.utc)
            e.stop_reason = "backend restarted during simulation"
            audit_service.record(db, "experiment.cancelled", "experiment", e.id, f"Experiment '{e.name}' cancelled: backend restarted")
        return len(stale)

    # ---- ticking ---------------------------------------------------------------------------
    def tick(self, now: float | None = None) -> dict:
        now = self.clock() if now is None else now
        finished: list[str] = []
        total_pps = total_bps = 0.0
        total_flows = 0
        with self.lock:
            for run in list(self.runs.values()):
                dt = max(0.0, min(now - run.last_tick, 5.0))
                run.last_tick = now
                remaining = max(0.0, run.duration - run.elapsed)
                dt = min(dt, remaining)
                run.elapsed += dt
                pps = bps = 0.0
                flows = 0
                for hid in run.host_ids:
                    jitter = 0.8 + 0.4 * self.rng.random()
                    host_pps = run.per_host_pps * jitter
                    exact = host_pps * dt + run.packet_remainder / max(len(run.host_ids), 1)
                    pkts = int(exact)
                    size_sum = sum(AVG_PACKET_BYTES[p] * w for p, w in run.protocol_weights.items())
                    nbytes = int(pkts * size_sum)
                    run.packets += pkts
                    run.bytes += nbytes
                    pps += host_pps
                    bps += host_pps * size_sum * 8
                    flows += run.flows_per_host
                    ht = self.host_totals.setdefault(run.host_names[hid], [0, 0])
                    ht[0] += pkts
                    ht[1] += nbytes
                    for proto, w in run.protocol_weights.items():
                        self.protocol_totals[proto] += int(pkts * w)
                run.pps, run.bps, run.flows = pps, bps, flows
                total_pps += pps
                total_bps += bps
                total_flows += flows
                if run.elapsed >= run.duration:
                    finished.append(run.experiment_id)
            running_snapshot = [
                {
                    "id": r.experiment_id,
                    "name": r.name,
                    "scenario_id": r.scenario_id,
                    "progress": round(min(r.elapsed / r.duration, 1.0), 3) if r.duration else 1.0,
                    "pps": round(r.pps, 1),
                    "packets": r.packets,
                }
                for r in self.runs.values()
            ]
            persist = {r.experiment_id: (r.packets, r.bytes) for r in self.runs.values()}

        if persist or finished:
            with self.db.session() as db:
                for exp_id, (p, b) in persist.items():
                    exp = db.get(Experiment, exp_id)
                    if exp is not None and exp.status == "simulated":
                        exp.simulated_packets, exp.simulated_bytes = p, b
                for exp_id in finished:
                    self._finish(db, exp_id, "completed", None)

        point = {
            "t": datetime.now(timezone.utc).isoformat(),
            "pps": round(total_pps, 2),
            "bps": round(total_bps, 2),
            "flows": total_flows,
        }
        with self.lock:
            self.history.append(point)
            self.last_point = point
        return self.snapshot(running_snapshot)

    def snapshot(self, running: list[dict] | None = None) -> dict:
        with self.lock:
            if running is None:
                running = [
                    {
                        "id": r.experiment_id,
                        "name": r.name,
                        "scenario_id": r.scenario_id,
                        "progress": round(min(r.elapsed / r.duration, 1.0), 3) if r.duration else 1.0,
                        "pps": round(r.pps, 1),
                        "packets": r.packets,
                    }
                    for r in self.runs.values()
                ]
            return {
                "type": "snapshot",
                "source": SOURCE_LABEL,
                "note": SOURCE_NOTE,
                "timestamp": self.last_point["t"] if "t" in self.last_point else datetime.now(timezone.utc).isoformat(),
                "pps": self.last_point["pps"],
                "bps": self.last_point["bps"],
                "flows": self.last_point["flows"],
                "running_experiments": len(running),
                "active": running,
                "emergency_stop_active": self.halted,
                "real_traffic_engine": False,
                "protocol_distribution": [{"protocol": k, "packets": v} for k, v in sorted(self.protocol_totals.items())],
                "host_activity": [
                    {"hostname": h, "packets": v[0], "bytes": v[1]}
                    for h, v in sorted(self.host_totals.items(), key=lambda kv: -kv[1][0])[:10]
                ],
            }

    def history_points(self) -> list[dict]:
        with self.lock:
            return list(self.history)

    def running_count(self) -> int:
        with self.lock:
            return len(self.runs)

    def is_running(self, exp_id: str) -> bool:
        with self.lock:
            return exp_id in self.runs
