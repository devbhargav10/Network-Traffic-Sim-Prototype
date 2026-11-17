from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_engine
from app.core.config import Settings
from app.core.database import get_db
from app.services import audit_service
from app.services.simulation_engine import SimulationEngine

router = APIRouter(tags=["health"])


@router.get("/health")
def health(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    engine: SimulationEngine = Depends(get_engine),
) -> dict:
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "error",
        "environment": settings.environment,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "1.0.0-phase1",
        "traffic_mode": "logical_simulation",
        "real_traffic_engine": False,
        "emergency_stop_active": engine.halted,
        "running_simulations": engine.running_count(),
        "lab_subnet": settings.lab_subnet,
    }


@router.post("/emergency-stop")
def emergency_stop(db: Session = Depends(get_db), engine: SimulationEngine = Depends(get_engine)) -> dict:
    """Immediately stop all simulations and block new starts until reset."""
    stopped = engine.emergency_stop(db, "emergency stop requested by administrator")
    return {"stopped": stopped, "emergency_stop_active": True}


@router.post("/emergency-stop/reset")
def reset_emergency_stop(db: Session = Depends(get_db), engine: SimulationEngine = Depends(get_engine)) -> dict:
    engine.reset_emergency_stop(db)
    return {"emergency_stop_active": False}


@router.get("/events")
def events(limit: int = 50, db: Session = Depends(get_db)) -> list[dict]:
    limit = max(1, min(limit, 200))
    return [
        {"id": e.id, "timestamp": e.timestamp, "event_type": e.event_type, "message": e.message}
        for e in audit_service.recent(db, limit)
    ]
