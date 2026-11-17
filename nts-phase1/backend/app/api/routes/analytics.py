from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_engine
from app.core.database import get_db
from app.schemas.analytics import OverviewAnalytics, TrafficAnalytics
from app.services import analytics_service
from app.services.simulation_engine import SimulationEngine

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=OverviewAnalytics)
def overview(db: Session = Depends(get_db), engine: SimulationEngine = Depends(get_engine)) -> OverviewAnalytics:
    return analytics_service.overview(db, engine)


@router.get("/traffic", response_model=TrafficAnalytics)
def traffic(db: Session = Depends(get_db), engine: SimulationEngine = Depends(get_engine)) -> TrafficAnalytics:
    return analytics_service.traffic(db, engine)
