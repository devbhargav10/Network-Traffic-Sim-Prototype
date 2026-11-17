"""NTS FastAPI application factory."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import analytics, devices, experiments, health, hosts, scenarios
from app.core.config import Settings, get_settings
from app.core.database import Database
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.services import host_service, scenario_service
from app.services.simulation_engine import SimulationEngine
from app.websocket.manager import ConnectionManager

logger = logging.getLogger("nts")


def init_data(db: Database, settings: Settings, engine: SimulationEngine) -> None:
    db.create_all()
    with db.session() as s:
        seeded = host_service.seed_default_hosts(s, settings.lab_subnet, settings.default_host_count)
        scenarios_created = scenario_service.seed_scenarios(s, settings)
        recovered = engine.recover_interrupted(s)
    logger.info(
        "database initialized",
        extra={"hosts_seeded": seeded, "scenarios_created": scenarios_created, "interrupted_recovered": recovered},
    )


def create_app(settings: Settings | None = None, *, run_ticker: bool = True) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    db = Database(settings.database_url)
    engine = SimulationEngine(db, settings)
    manager = ConnectionManager()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_data(db, settings, engine)
        task = None
        if run_ticker:

            async def ticker() -> None:
                while True:
                    await asyncio.sleep(settings.tick_interval_seconds)
                    try:
                        snapshot = engine.tick()
                        await manager.broadcast(snapshot)
                    except Exception:  # keep the loop alive
                        logger.exception("simulation tick failed")

            task = asyncio.create_task(ticker())
        logger.info("NTS started", extra={"mode": "logical_simulation", "real_traffic": False})
        try:
            yield
        finally:
            if task:
                task.cancel()
            with db.session() as s:
                engine.emergency_stop(s, "backend shutting down")
            db.dispose()

    app = FastAPI(
        title="Network Traffic Simulator (NTS)",
        version="1.0.0-phase1",
        description="Phase 1: management and logical-simulation foundation. No network traffic is generated.",
        lifespan=lifespan,
    )
    app.state.db = db
    app.state.engine = engine
    app.state.settings = settings
    app.state.ws_manager = manager

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )
    register_error_handlers(app)

    for r in (health, hosts, devices, scenarios, experiments, analytics):
        app.include_router(r.router, prefix="/api")

    @app.websocket("/ws/analytics")
    async def ws_analytics(ws: WebSocket) -> None:
        origin = ws.headers.get("origin")
        if origin and origin not in settings.cors_origin_list:
            # Prevent cross-site WebSocket hijacking from arbitrary web pages.
            await ws.close(code=1008)
            return
        await manager.connect(ws)
        try:
            await ws.send_json(engine.snapshot())
            while True:
                await ws.receive_text()  # clients send nothing meaningful; detects disconnects
        except WebSocketDisconnect:
            pass
        finally:
            await manager.disconnect(ws)

    return app


def _default_app() -> FastAPI:
    return create_app()


app = _default_app()
