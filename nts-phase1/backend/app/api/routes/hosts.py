from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.host import (
    HOST_CATEGORIES,
    OPERATING_SYSTEMS,
    TRAFFIC_PROFILES,
    HostBulkAction,
    HostBulkResult,
    HostCreate,
    HostMeta,
    HostOut,
    HostPage,
    HostUpdate,
)
from app.services import host_service

router = APIRouter(prefix="/hosts", tags=["hosts"])


@router.get("", response_model=HostPage)
def list_hosts(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    status_filter: Literal["enabled", "disabled"] | None = Query(None, alias="status"),
    os: str | None = Query(None, max_length=64),
    db: Session = Depends(get_db),
) -> HostPage:
    items, total = host_service.list_hosts(db, page=page, page_size=page_size, search=search, status=status_filter, os_name=os)
    return HostPage(
        items=[HostOut.model_validate(h) for h in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=host_service.pages_for(total, page_size),
    )


@router.get("/meta", response_model=HostMeta)
def host_meta() -> HostMeta:
    return HostMeta(operating_systems=OPERATING_SYSTEMS, categories=HOST_CATEGORIES, traffic_profiles=TRAFFIC_PROFILES)


@router.post("/bulk", response_model=HostBulkResult)
def bulk_hosts(body: HostBulkAction, db: Session = Depends(get_db)) -> HostBulkResult:
    updated, skipped = host_service.bulk_set_status(db, body.ids, body.action)
    reason = "Some hosts were skipped (not found or in use by a running experiment)" if skipped else None
    return HostBulkResult(updated=updated, skipped=skipped, reason=reason)


@router.post("", response_model=HostOut, status_code=status.HTTP_201_CREATED)
def create_host(body: HostCreate, db: Session = Depends(get_db)) -> HostOut:
    return HostOut.model_validate(host_service.create_host(db, body))


@router.get("/{host_id}", response_model=HostOut)
def get_host(host_id: str, db: Session = Depends(get_db)) -> HostOut:
    return HostOut.model_validate(host_service.get_host(db, host_id))


@router.put("/{host_id}", response_model=HostOut)
def update_host(host_id: str, body: HostUpdate, db: Session = Depends(get_db)) -> HostOut:
    return HostOut.model_validate(host_service.update_host(db, host_id, body))


@router.delete("/{host_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_host(host_id: str, db: Session = Depends(get_db)) -> Response:
    host_service.delete_host(db, host_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
