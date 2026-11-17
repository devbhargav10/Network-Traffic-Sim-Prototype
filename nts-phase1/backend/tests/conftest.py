from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture()
def settings(tmp_path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        environment="test",
        _env_file=None,
    )


@pytest.fixture()
def app(settings):
    return create_app(settings, run_ticker=False)


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def engine(app):
    return app.state.engine


def make_device(client, **over):
    body = {
        "name": "Lab-Core-1",
        "ip_address": "10.66.1.1",
        "device_type": "server",
        "description": "test",
        "lab_subnet": "10.66.1.0/24",
        "role": "destination",
        **over,
    }
    return client.post("/api/devices", json=body)


def authorize(client, device_id: str):
    return client.post(
        f"/api/devices/{device_id}/authorize", json={"confirm": True, "acknowledge_path_not_verified": True}
    )


def host_ids(client, n=3) -> list[str]:
    return [h["id"] for h in client.get("/api/hosts", params={"page_size": n}).json()["items"]]
