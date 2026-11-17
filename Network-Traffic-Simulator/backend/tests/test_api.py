import os, tempfile, uuid
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine

# Uses the development database; tests exercise validation and seeded catalogue.
def test_health():
    with TestClient(app) as client:
        r=client.get("/api/health")
        assert r.status_code==200
        assert r.json()["network_transmission_enabled"] is False

def test_seeded_hosts_and_scenarios():
    with TestClient(app) as client:
        assert len(client.get("/api/hosts").json()) >= 50
        assert len(client.get("/api/scenarios").json()) >= 7

def test_public_device_ip_rejected():
    with TestClient(app) as client:
        r=client.post("/api/devices",json={"name":"Public target","ip_address":"8.8.8.8","device_type":"Router"})
        assert r.status_code==422

def test_private_device_requires_authorization_for_experiment():
    with TestClient(app) as client:
        suffix=(uuid.uuid4().int % 200) + 20
        device=client.post("/api/devices",json={"name":f"Lab router test {suffix}","ip_address":f"10.250.250.{suffix}","device_type":"Router"})
        assert device.status_code==201
        scenarios=client.get("/api/scenarios").json()
        exp=client.post("/api/experiments",json={"name":"Authorization test","scenario_id":scenarios[0]["id"],
          "destination_device_id":device.json()["id"],"host_count":2,"duration_seconds":30,"intensity":"Low"})
        assert exp.status_code==403
