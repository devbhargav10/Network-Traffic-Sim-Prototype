from __future__ import annotations

from tests.conftest import authorize, host_ids, make_device


def exp_body(client, device_id=None, **over):
    return {
        "name": "ICMP baseline",
        "description": "d",
        "scenario_id": "icmp-activity",
        "scenario_config": {"source_host_count": 3, "rate_pps": 4},
        "host_ids": host_ids(client, 3),
        "device_id": device_id,
        "duration_seconds": 20,
        "intensity": "low",
        "notes": "",
        **over,
    }


def ready_experiment(client, **over):
    dev = make_device(client).json()
    authorize(client, dev["id"])
    r = client.post("/api/experiments", json=exp_body(client, dev["id"], **over))
    assert r.status_code == 201, r.text
    return r.json(), dev


def test_scenarios_retrieval(client):
    scs = client.get("/api/scenarios").json()
    assert len(scs) == 7
    ids = {s["id"] for s in scs}
    assert {"icmp-activity", "tcp-connections", "udp-traffic", "dns-activity", "http-activity", "port-scan-emulation", "mixed-traffic"} <= ids
    one = client.get("/api/scenarios/icmp-activity").json()
    for key in ("name", "description", "protocol", "default_config", "max_duration_seconds", "safety_classification", "enabled"):
        assert key in one
    assert client.get("/api/scenarios/nope").status_code == 404


def test_rate_ceilings_are_conservative(client):
    for s in client.get("/api/scenarios").json():
        for f in s["config_schema"]:
            if "rate" in f["key"] or "pps" in f["key"] or "per_second" in f["key"]:
                assert f["max"] <= 100


def test_draft_configured_ready_status_derivation(client):
    r = client.post("/api/experiments", json={"name": "Just a name"})
    assert r.status_code == 201 and r.json()["status"] == "draft"
    dev = make_device(client).json()
    r = client.post("/api/experiments", json=exp_body(client, dev["id"]))
    assert r.json()["status"] == "configured"  # complete but destination not authorized
    assert any("not authorized" in i for i in r.json()["readiness_issues"])
    authorize(client, dev["id"])
    assert client.get(f"/api/experiments/{r.json()['id']}").json()["status"] == "ready"


def test_experiment_creation_validation(client):
    dev = make_device(client).json()
    assert client.post("/api/experiments", json=exp_body(client, dev["id"], intensity="high")).status_code == 422
    assert client.post("/api/experiments", json=exp_body(client, dev["id"], scenario_id="nope")).status_code == 422
    assert client.post("/api/experiments", json=exp_body(client, "missing")).status_code == 422
    assert client.post("/api/experiments", json=exp_body(client, dev["id"], host_ids=["bogus"])).status_code == 422
    assert client.post("/api/experiments", json=exp_body(client, dev["id"], duration_seconds=100000)).status_code == 422
    assert client.post("/api/experiments", json=exp_body(client, dev["id"], duration_seconds=301)).status_code == 422
    over = {"source_host_count": 3, "rate_pps": 5000}
    assert client.post("/api/experiments", json=exp_body(client, dev["id"], scenario_config=over)).status_code == 422
    assert client.post("/api/experiments", json=exp_body(client, dev["id"], scenario_config={"evil": 1})).status_code == 422


def test_start_requires_authorized_destination(client):
    dev = make_device(client).json()
    exp = client.post("/api/experiments", json=exp_body(client, dev["id"])).json()
    r = client.post(f"/api/experiments/{exp['id']}/start")
    assert r.status_code == 409
    assert r.json()["code"] == "experiment_not_ready"


def test_start_stop_state_transitions(client, engine):
    exp, _ = ready_experiment(client)
    assert exp["status"] == "ready"
    started = client.post(f"/api/experiments/{exp['id']}/start")
    assert started.status_code == 200
    s = started.json()
    assert s["status"] == "simulated"
    assert s["mode"] == "logical_simulation"
    assert s["real_traffic_generated"] is False and s["sna_telemetry_observed"] is False
    # cannot start twice / edit / delete while running
    assert client.post(f"/api/experiments/{exp['id']}/start").status_code == 409
    assert client.delete(f"/api/experiments/{exp['id']}").status_code == 409
    assert client.put(f"/api/experiments/{exp['id']}", json=exp_body(client, exp["device_id"])).status_code == 409
    stopped = client.post(f"/api/experiments/{exp['id']}/stop")
    assert stopped.status_code == 200 and stopped.json()["status"] == "cancelled"
    assert client.post(f"/api/experiments/{exp['id']}/stop").status_code == 409
    assert client.post(f"/api/experiments/{exp['id']}/start").status_code == 409


def test_experiment_completes_after_duration(client, engine):
    exp, _ = ready_experiment(client, duration_seconds=5)
    client.post(f"/api/experiments/{exp['id']}/start")
    base = engine.runs[exp["id"]].started
    snap = engine.tick(base + 2)
    assert snap["running_experiments"] == 1 and snap["pps"] > 0
    assert snap["source"] == "SIMULATED"
    engine.tick(base + 6)
    done = client.get(f"/api/experiments/{exp['id']}").json()
    assert done["status"] == "completed"
    assert done["simulated_packets"] > 0
    assert engine.running_count() == 0
    assert client.get("/api/analytics/overview").json()["current_pps"] == 0


def test_revoking_authorization_stops_running_simulation(client):
    exp, dev = ready_experiment(client)
    client.post(f"/api/experiments/{exp['id']}/start")
    client.post(f"/api/devices/{dev['id']}/revoke")
    got = client.get(f"/api/experiments/{exp['id']}").json()
    assert got["status"] == "cancelled"
    assert "revoked" in got["stop_reason"]


def test_emergency_stop_halts_and_blocks_new_runs(client):
    exp, _ = ready_experiment(client)
    client.post(f"/api/experiments/{exp['id']}/start")
    res = client.post("/api/emergency-stop").json()
    assert res["stopped"] == 1
    assert client.get(f"/api/experiments/{exp['id']}").json()["status"] == "cancelled"
    other = client.post(f"/api/experiments/{exp['id']}/duplicate").json()
    assert client.post(f"/api/experiments/{other['id']}/start").status_code == 409
    client.post("/api/emergency-stop/reset")
    assert client.post(f"/api/experiments/{other['id']}/start").status_code == 200


def test_edit_duplicate_delete(client):
    exp, dev = ready_experiment(client)
    r = client.put(f"/api/experiments/{exp['id']}", json=exp_body(client, dev["id"], name="Renamed", intensity="medium"))
    assert r.status_code == 200 and r.json()["name"] == "Renamed" and r.json()["intensity"] == "medium"
    dup = client.post(f"/api/experiments/{exp['id']}/duplicate").json()
    assert dup["id"] != exp["id"] and dup["name"].endswith("(copy)") and dup["status"] == "ready"
    assert client.delete(f"/api/experiments/{dup['id']}").status_code == 204
    assert client.get(f"/api/experiments/{dup['id']}").status_code == 404


def test_service_scenarios_require_server_destination(client):
    dev = make_device(client, device_type="router").json()
    authorize(client, dev["id"])
    body = exp_body(client, dev["id"], scenario_id="dns-activity", scenario_config={"source_host_count": 2})
    exp = client.post("/api/experiments", json=body).json()
    assert exp["status"] == "configured"
    assert any("Server" in i for i in exp["readiness_issues"])


def test_disabled_host_blocks_readiness_and_in_use_protection(client):
    exp, dev = ready_experiment(client)
    hid = exp["host_ids"][0]
    assert client.delete(f"/api/hosts/{hid}").status_code == 409  # selected by experiment
    client.post("/api/hosts/bulk", json={"ids": [hid], "action": "disable"})
    assert client.get(f"/api/experiments/{exp['id']}").json()["status"] == "configured"
    assert client.delete(f"/api/devices/{dev['id']}").status_code == 409


def test_history_filter_and_pagination(client):
    exp, _ = ready_experiment(client)
    client.post(f"/api/experiments/{exp['id']}/start")
    client.post(f"/api/experiments/{exp['id']}/stop")
    res = client.get("/api/experiments", params={"status": "cancelled"}).json()
    assert res["total"] == 1
    item = res["items"][0]
    assert item["status"] == "cancelled" and item["device_ip"] == "10.66.1.1" and item["started_at"] and item["ended_at"]
    assert client.get("/api/experiments", params={"status": "bogus"}).status_code == 422


def test_audit_trail_records_activity(client):
    exp, _ = ready_experiment(client)
    client.post(f"/api/experiments/{exp['id']}/start")
    types = [e["event_type"] for e in client.get("/api/events").json()]
    assert "experiment.started" in types and "device.authorized" in types and "experiment.created" in types


def test_analytics_overview_and_traffic(client, engine):
    ov = client.get("/api/analytics/overview").json()
    assert ov["source"] == "SIMULATED"
    assert ov["total_hosts"] == 50 and ov["active_hosts"] == 50
    assert ov["configured_devices"] == 0 and ov["running_experiments"] == 0
    assert ov["current_pps"] == 0 and ov["total_simulated_packets"] == 0
    assert ov["real_traffic_engine"] is False

    exp, _ = ready_experiment(client)
    client.post(f"/api/experiments/{exp['id']}/start")
    base = engine.runs[exp["id"]].started
    engine.tick(base + 1)
    engine.tick(base + 2)
    ov = client.get("/api/analytics/overview").json()
    assert ov["running_experiments"] == 1 and ov["current_pps"] > 0 and ov["total_simulated_packets"] > 0
    tr = client.get("/api/analytics/traffic").json()
    assert tr["source"] == "SIMULATED" and "NOT measurements" in tr["note"]
    assert len(tr["points"]) == 2
    assert tr["protocol_distribution"][0]["protocol"] == "ICMP"
    assert tr["host_activity"] and tr["timeline"]


def test_websocket_origin_check_and_snapshot(app):
    from fastapi.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect
    import pytest

    with TestClient(app) as c:
        with c.websocket_connect("/ws/analytics", headers={"origin": "http://localhost:3000"}) as ws:
            msg = ws.receive_json()
            assert msg["type"] == "snapshot" and msg["source"] == "SIMULATED"
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/ws/analytics", headers={"origin": "http://evil.example"}) as ws:
                ws.receive_json()
