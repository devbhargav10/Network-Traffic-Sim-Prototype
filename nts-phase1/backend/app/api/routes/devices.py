from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_engine
from app.core.database import get_db
from app.schemas.network_device import (
    AuthorizeRequest,
    DeviceCreate,
    DeviceOut,
    DeviceUpdate,
    ReachabilityResult,
)
from app.services import device_service
from app.services.simulation_engine import SimulationEngine

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("", response_model=list[DeviceOut])
def list_devices(db: Session = Depends(get_db)) -> list[DeviceOut]:
    return [DeviceOut.model_validate(d) for d in device_service.list_devices(db)]


@router.post("", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
def create_device(body: DeviceCreate, db: Session = Depends(get_db)) -> DeviceOut:
    return DeviceOut.model_validate(device_service.create_device(db, body))


@router.get("/{device_id}", response_model=DeviceOut)
def get_device(device_id: str, db: Session = Depends(get_db)) -> DeviceOut:
    return DeviceOut.model_validate(device_service.get_device(db, device_id))


@router.put("/{device_id}", response_model=DeviceOut)
def update_device(device_id: str, body: DeviceUpdate, db: Session = Depends(get_db)) -> DeviceOut:
    return DeviceOut.model_validate(device_service.update_device(db, device_id, body))


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(device_id: str, db: Session = Depends(get_db)) -> Response:
    device_service.delete_device(db, device_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{device_id}/authorize", response_model=DeviceOut)
def authorize_device(device_id: str, body: AuthorizeRequest, db: Session = Depends(get_db)) -> DeviceOut:
    return DeviceOut.model_validate(device_service.authorize_device(db, device_id, body))


@router.post("/{device_id}/revoke", response_model=DeviceOut)
def revoke_device(
    device_id: str, db: Session = Depends(get_db), engine: SimulationEngine = Depends(get_engine)
) -> DeviceOut:
    return DeviceOut.model_validate(device_service.revoke_device(db, device_id, engine))


@router.post("/{device_id}/set-default", response_model=DeviceOut)
def set_default_device(device_id: str, db: Session = Depends(get_db)) -> DeviceOut:
    return DeviceOut.model_validate(device_service.set_default(db, device_id))


@router.post("/{device_id}/test-reachability", response_model=ReachabilityResult, status_code=status.HTTP_501_NOT_IMPLEMENTED)
def test_reachability(device_id: str, db: Session = Depends(get_db)) -> ReachabilityResult:
    """Placeholder: reachability testing is a future feature and never runs automatically."""
    device_service.get_device(db, device_id)
    return ReachabilityResult(
        implemented=False,
        message="Reachability testing is not implemented in Phase 1. NTS never probes or scans entered IP addresses.",
    )
