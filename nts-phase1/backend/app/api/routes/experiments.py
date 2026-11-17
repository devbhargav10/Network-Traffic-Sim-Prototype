from __future__ import annotations

import math
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_engine
from app.core.config import Settings
from app.core.database import get_db
from app.schemas.experiment import ExperimentCreate, ExperimentOut, ExperimentPage, ExperimentUpdate
from app.services import experiment_service as svc
from app.services.simulation_engine import SimulationEngine

router = APIRouter(prefix="/experiments", tags=["experiments"])


@router.get("", response_model=ExperimentPage)
def list_experiments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Literal["draft", "configured", "ready", "simulated", "completed", "cancelled"] | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    engine: SimulationEngine = Depends(get_engine),
) -> ExperimentPage:
    items, total = svc.list_experiments(db, settings, page=page, page_size=page_size, status=status_filter)
    return ExperimentPage(
        items=[svc.to_out(db, e, settings, engine) for e in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


@router.post("", response_model=ExperimentOut, status_code=status.HTTP_201_CREATED)
def create_experiment(
    body: ExperimentCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    engine: SimulationEngine = Depends(get_engine),
) -> ExperimentOut:
    return svc.to_out(db, svc.create_experiment(db, body, settings), settings, engine)


@router.get("/{exp_id}", response_model=ExperimentOut)
def get_experiment(
    exp_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    engine: SimulationEngine = Depends(get_engine),
) -> ExperimentOut:
    exp = svc.get_experiment(db, exp_id)
    svc.derive_status(db, exp, settings)
    return svc.to_out(db, exp, settings, engine)


@router.put("/{exp_id}", response_model=ExperimentOut)
def update_experiment(
    exp_id: str,
    body: ExperimentUpdate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    engine: SimulationEngine = Depends(get_engine),
) -> ExperimentOut:
    return svc.to_out(db, svc.update_experiment(db, exp_id, body, settings), settings, engine)


@router.delete("/{exp_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_experiment(exp_id: str, db: Session = Depends(get_db)) -> Response:
    svc.delete_experiment(db, exp_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{exp_id}/duplicate", response_model=ExperimentOut, status_code=status.HTTP_201_CREATED)
def duplicate_experiment(
    exp_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    engine: SimulationEngine = Depends(get_engine),
) -> ExperimentOut:
    return svc.to_out(db, svc.duplicate_experiment(db, exp_id, settings), settings, engine)


@router.post("/{exp_id}/start", response_model=ExperimentOut)
def start_experiment(
    exp_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    engine: SimulationEngine = Depends(get_engine),
) -> ExperimentOut:
    return svc.to_out(db, svc.start_experiment(db, exp_id, engine, settings), settings, engine)


@router.post("/{exp_id}/stop", response_model=ExperimentOut)
def stop_experiment(
    exp_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    engine: SimulationEngine = Depends(get_engine),
) -> ExperimentOut:
    return svc.to_out(db, svc.stop_experiment(db, exp_id, engine), settings, engine)
