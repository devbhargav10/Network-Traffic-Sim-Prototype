from __future__ import annotations

import ipaddress
import platform
import subprocess
import socket
import ssl
import threading
import time
import uuid
from datetime import datetime, timezone
from http.client import HTTPConnection, HTTPSConnection
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator, model_validator

app = FastAPI(title="NDR LAN Simulator API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3002", "http://127.0.0.1:3002"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

RFC1918 = tuple(ipaddress.ip_network(x) for x in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
MAX_RATE = 2000000
MAX_EVENTS = 50000000
MAX_DURATION = 3600
runs: dict[str, dict] = {}
run_lock = threading.Lock()


def validate_private_ip(value: str) -> str:
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError as exc:
        raise ValueError("Enter a valid IPv4 address") from exc
    if address.version != 4 or not any(address in network for network in RFC1918):
        raise ValueError("Only RFC1918 private IPv4 targets are allowed")
    return str(address)


class TargetInput(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    ip: str
    device_type: Literal["Wireless controller", "Switch", "Router", "Server", "Other"]

    @field_validator("ip")
    @classmethod
    def private_ip_only(cls, value: str) -> str:
        return validate_private_ip(value)


class RunInput(BaseModel):
    target_name: str = Field(min_length=1, max_length=60)
    target_ip: str
    port: int | None = Field(default=None, ge=1, le=65535)
    protocol: Literal["TCP connect", "HTTP GET", "HTTPS GET", "ICMP echo"]
    duration: int = Field(ge=1, le=MAX_DURATION)
    rate: float = Field(ge=0.1, le=MAX_RATE)
    max_events: int = Field(ge=1, le=MAX_EVENTS)
    path: str = Field(default="/", min_length=1, max_length=128)

    @field_validator("target_ip")
    @classmethod
    def private_ip_only(cls, value: str) -> str:
        return validate_private_ip(value)

    @field_validator("path")
    @classmethod
    def safe_path(cls, value: str) -> str:
        if not value.startswith("/") or "\r" in value or "\n" in value:
            raise ValueError("HTTP path must start with / and contain no line breaks")
        return value

    @model_validator(mode="after")
    def require_port_except_icmp(self):
        if self.protocol != "ICMP echo" and self.port is None:
            raise ValueError("A destination port is required for TCP and HTTP methods")
        return self


def probe(run: dict) -> tuple[str, str]:
    ip, port = run["target_ip"], run["port"]
    if run["protocol"] == "ICMP echo":
        try:
            if platform.system() == "Windows":
                command = ["ping", "-n", "1", "-w", "1000", ip]
            else:
                command = ["ping", "-c", "1", "-W", "1", ip]
            result = subprocess.run(command, capture_output=True, text=True, timeout=3, check=False)
            if result.returncode == 0:
                return "Reachable", "ICMP echo reply received"
            return "No response", "ICMP echo timed out or the device did not reply"
        except (OSError, subprocess.TimeoutExpired) as exc:
            return "No response", f"ICMP check failed: {str(exc)[:150]}"
    timeout = 2.0
    if run["protocol"] == "TCP connect":
        try:
            with socket.create_connection((ip, port), timeout=timeout):
                return "Reachable", "TCP connection established and closed"
        except OSError as exc:
            return "Unreachable", str(exc)[:180]

    connection = None
    try:
        if run["protocol"] == "HTTPS GET":
            connection = HTTPSConnection(ip, port, timeout=timeout, context=ssl._create_unverified_context())
        else:
            connection = HTTPConnection(ip, port, timeout=timeout)
        connection.request("GET", run["path"], headers={"User-Agent": "NDR-Lab-Simulator/1.0", "Connection": "close"})
        response = connection.getresponse()
        response.read(1024)
        return "Responded", f"HTTP {response.status} {response.reason}"[:180]
    except OSError as exc:
        return "No response", str(exc)[:180]
    finally:
        if connection:
            connection.close()


def run_worker(run_id: str) -> None:
    with run_lock:
        run = runs[run_id]
    stop: threading.Event = run["_stop"]
    interval = 1.0 / run["rate"]
    deadline = time.monotonic() + run["duration"]
    next_at = time.monotonic()
    terminal_status = "Completed"
    try:
        while not stop.is_set() and time.monotonic() < deadline and len(run["events"]) < run["max_events"]:
            try:
                result, detail = probe(run)
            except Exception as exc:
                result, detail = "Error", f"Probe failed: {str(exc)[:180]}"
            event = {
                "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "target": run["target_name"],
                "ip": run["target_ip"],
                "protocol": run["protocol"],
                "destination": f"{run['target_ip']}:{run['port']}" if run["port"] is not None else run["target_ip"],
                "result": result,
                "detail": detail,
            }
            with run_lock:
                run["events"].append(event)
            next_at += interval
            stop.wait(max(0.0, min(interval, next_at - time.monotonic())))
    except Exception as exc:
        terminal_status = "Failed"
        run["error"] = str(exc)[:180]
    finally:
        with run_lock:
            run["status"] = "Stopped" if stop.is_set() else terminal_status
            run["finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "NDR LAN Simulator API",
        "max_rate": MAX_RATE,
        "max_events": MAX_EVENTS,
        "supported_protocols": ["TCP connect", "HTTP GET", "HTTPS GET", "ICMP echo"],
    }


@app.post("/api/targets/validate")
def validate_target(target: TargetInput):
    return {"valid": True, "target": target.model_dump()}


@app.post("/api/runs")
def create_run(payload: RunInput):
    run_id = f"SIM-{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
    run = {**payload.model_dump(), "id": run_id, "status": "Running", "events": [], "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "finished_at": None, "_stop": threading.Event()}
    with run_lock:
        for active in runs.values():
            if active["status"] in {"Running", "Stopping"}:
                raise HTTPException(status_code=409, detail="A simulation is already running. Stop it before starting another.")
        finished_ids = [key for key, item in runs.items() if item["status"] not in {"Running", "Stopping"}]
        while len(runs) >= 50 and finished_ids:
            del runs[finished_ids.pop(0)]
        runs[run_id] = run
    threading.Thread(target=run_worker, args=(run_id,), daemon=True).start()
    return public_run(run)


def public_run(run: dict) -> dict:
    return {k: v for k, v in run.items() if not k.startswith("_")}


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    with run_lock:
        run = runs.get(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Simulation not found")
        return public_run(run)


@app.post("/api/runs/{run_id}/stop")
def stop_run(run_id: str):
    with run_lock:
        run = runs.get(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Simulation not found")
        if run["status"] == "Running":
            run["_stop"].set()
            run["status"] = "Stopping"
        return public_run(run)
