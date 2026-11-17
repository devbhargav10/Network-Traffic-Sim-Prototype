from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app


def host_body(**over):
    return {
        "hostname": "LAB-X-01",
        "ip_address": "192.168.250.200",
        "mac_address": "02:AA:BB:CC:DD:01",
        "operating_system": "Windows 11",
        "category": "Workstation",
        "status": "enabled",
        "traffic_profile": "Idle",
        **over,
    }


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["real_traffic_engine"] is False
    assert body["traffic_mode"] == "logical_simulation"


def test_default_fifty_hosts_seeded_deterministically(client):
    page = client.get("/api/hosts", params={"page_size": 100}).json()
    assert page["total"] == 50
    names = [h["hostname"] for h in page["items"]]
    assert names[0] == "NTS-HOST-001" and names[-1] == "NTS-HOST-050"
    assert len({h["ip_address"] for h in page["items"]}) == 50
    assert len({h["mac_address"] for h in page["items"]}) == 50
    assert all(h["ip_address"].startswith("192.168.250.") for h in page["items"])
    assert all(h["logical_only"] for h in page["items"])


def test_seed_is_idempotent_and_persists_across_restart(settings):
    with TestClient(create_app(settings, run_ticker=False)) as c1:
        hid = c1.get("/api/hosts").json()["items"][0]["id"]
        assert c1.post("/api/hosts", json=host_body()).status_code == 201
        # Delete a seeded host; it must not come back after restart.
        assert c1.delete(f"/api/hosts/{hid}").status_code == 204
    with TestClient(create_app(settings, run_ticker=False)) as c2:
        page = c2.get("/api/hosts", params={"page_size": 100}).json()
        assert page["total"] == 50  # 50 - 1 deleted + 1 added
        assert hid not in [h["id"] for h in page["items"]]
        assert "LAB-X-01" in [h["hostname"] for h in page["items"]]


def test_create_get_update_delete_host(client):
    r = client.post("/api/hosts", json=host_body())
    assert r.status_code == 201
    host = r.json()
    assert client.get(f"/api/hosts/{host['id']}").json()["hostname"] == "LAB-X-01"
    r = client.put(f"/api/hosts/{host['id']}", json=host_body(operating_system="Ubuntu 22.04", status="disabled"))
    assert r.status_code == 200 and r.json()["status"] == "disabled"
    assert client.delete(f"/api/hosts/{host['id']}").status_code == 204
    assert client.get(f"/api/hosts/{host['id']}").status_code == 404


def test_duplicate_ip_prevented(client):
    client.post("/api/hosts", json=host_body())
    r = client.post("/api/hosts", json=host_body(hostname="LAB-X-02", mac_address="02:AA:BB:CC:DD:02"))
    assert r.status_code == 409
    assert "IP address" in r.json()["detail"]


def test_duplicate_mac_prevented(client):
    client.post("/api/hosts", json=host_body())
    r = client.post("/api/hosts", json=host_body(hostname="LAB-X-02", ip_address="192.168.250.201"))
    assert r.status_code == 409
    assert "MAC" in r.json()["detail"]


def test_host_validation(client):
    assert client.post("/api/hosts", json=host_body(ip_address="8.8.8.8")).status_code == 422
    assert client.post("/api/hosts", json=host_body(mac_address="nope")).status_code == 422
    assert client.post("/api/hosts", json=host_body(hostname="bad name!")).status_code == 422


def test_search_filter_pagination_and_bulk(client):
    page = client.get("/api/hosts", params={"page_size": 10, "page": 2}).json()
    assert page["page"] == 2 and page["pages"] == 5 and len(page["items"]) == 10
    assert client.get("/api/hosts", params={"search": "NTS-HOST-007"}).json()["total"] == 1
    ids = [h["id"] for h in client.get("/api/hosts", params={"page_size": 5}).json()["items"]]
    res = client.post("/api/hosts/bulk", json={"ids": ids, "action": "disable"}).json()
    assert res["updated"] == 5
    assert client.get("/api/hosts", params={"status": "disabled"}).json()["total"] == 5
    res = client.post("/api/hosts/bulk", json={"ids": ids, "action": "enable"}).json()
    assert res["updated"] == 5
    some_os = client.get("/api/hosts", params={"page_size": 1}).json()["items"][0]["operating_system"]
    assert client.get("/api/hosts", params={"os": some_os}).json()["total"] >= 1
