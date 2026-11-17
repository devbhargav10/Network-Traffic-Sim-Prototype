from __future__ import annotations

import pytest

from tests.conftest import authorize, make_device


def test_create_device_is_unauthorized_by_default(client):
    r = make_device(client)
    assert r.status_code == 201
    d = r.json()
    assert d["ip_address"] == "10.66.1.1"
    assert d["authorization_status"] == "unauthorized"
    assert d["authorized_at"] is None
    assert "does not prove" in d["note"]


@pytest.mark.parametrize("ip", ["10.0.0.5", "172.16.4.9", "192.168.1.1", "172.31.255.254"])
def test_private_ips_accepted(client, ip):
    assert make_device(client, ip_address=ip, lab_subnet=None).status_code == 201


@pytest.mark.parametrize(
    "ip",
    ["8.8.8.8", "1.1.1.1", "172.32.0.1", "11.0.0.1", "127.0.0.1", "169.254.1.1", "100.64.0.1"],
)
def test_public_and_non_lab_ips_rejected(client, ip):
    r = make_device(client, ip_address=ip, lab_subnet=None)
    assert r.status_code == 422


@pytest.mark.parametrize("ip", ["224.0.0.1", "239.255.255.250", "255.255.255.255", "0.0.0.0"])
def test_multicast_broadcast_unspecified_rejected(client, ip):
    assert make_device(client, ip_address=ip, lab_subnet=None).status_code == 422


@pytest.mark.parametrize("ip", ["10.66.1.0/24", "10.66.1.1/32", "not-an-ip", "10.66.1", "", "10.66.1.256"])
def test_cidr_and_malformed_rejected(client, ip):
    assert make_device(client, ip_address=ip, lab_subnet=None).status_code == 422


def test_subnet_broadcast_and_outside_subnet_rejected(client):
    assert make_device(client, ip_address="10.66.1.255").status_code == 422
    assert make_device(client, ip_address="10.66.1.0").status_code == 422
    assert make_device(client, ip_address="10.67.1.1").status_code == 422


def test_public_lab_subnet_rejected(client):
    assert make_device(client, ip_address="10.66.1.1", lab_subnet="8.8.8.0/24").status_code == 422
    assert make_device(client, ip_address="10.66.1.1", lab_subnet="10.0.0.0/8").status_code == 422


def test_duplicate_device_ip_and_name(client):
    make_device(client)
    assert make_device(client, name="Other").status_code == 409
    assert make_device(client, ip_address="10.66.1.2").status_code == 409


def test_authorization_requires_explicit_confirmation(client):
    d = make_device(client).json()
    url = f"/api/devices/{d['id']}/authorize"
    assert client.post(url, json={"confirm": False, "acknowledge_path_not_verified": True}).status_code == 422
    assert client.post(url, json={"confirm": True}).status_code == 422
    assert client.post(url, json={}).status_code == 422
    assert client.get(f"/api/devices/{d['id']}").json()["authorization_status"] == "unauthorized"


def test_authorize_and_revoke_store_timestamps(client):
    d = make_device(client).json()
    ok = authorize(client, d["id"])
    assert ok.status_code == 200
    body = ok.json()
    assert body["authorization_status"] == "authorized" and body["authorized_at"]
    revoked = client.post(f"/api/devices/{d['id']}/revoke").json()
    assert revoked["authorization_status"] == "revoked" and revoked["revoked_at"]
    assert client.post(f"/api/devices/{d['id']}/revoke").status_code == 409


def test_default_destination_requires_authorization(client):
    d = make_device(client).json()
    assert client.post(f"/api/devices/{d['id']}/set-default").status_code == 409
    authorize(client, d["id"])
    r = client.post(f"/api/devices/{d['id']}/set-default")
    assert r.status_code == 200 and r.json()["is_default_destination"] is True
    client.post(f"/api/devices/{d['id']}/revoke")
    assert client.get(f"/api/devices/{d['id']}").json()["is_default_destination"] is False


def test_changing_ip_resets_authorization(client):
    d = make_device(client).json()
    authorize(client, d["id"])
    body = {k: d[k] for k in ("name", "device_type", "description", "lab_subnet", "role")}
    r = client.put(f"/api/devices/{d['id']}", json={**body, "ip_address": "10.66.1.9"})
    assert r.status_code == 200
    assert r.json()["authorization_status"] == "unauthorized"
    assert r.json()["authorized_at"] is None


def test_reachability_is_not_implemented_and_never_probes(client):
    d = make_device(client).json()
    r = client.post(f"/api/devices/{d['id']}/test-reachability")
    assert r.status_code == 501
    assert r.json()["implemented"] is False


def test_delete_device(client):
    d = make_device(client).json()
    assert client.delete(f"/api/devices/{d['id']}").status_code == 204
    assert client.get(f"/api/devices/{d['id']}").status_code == 404
    assert client.get("/api/devices").json() == []
