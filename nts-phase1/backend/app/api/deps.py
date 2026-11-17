from __future__ import annotations

from fastapi import Request

from app.core.config import Settings
from app.services.simulation_engine import SimulationEngine


def get_engine(request: Request) -> SimulationEngine:
    return request.app.state.engine


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings
