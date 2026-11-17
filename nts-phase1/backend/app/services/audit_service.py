from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditEvent

logger = logging.getLogger("nts.audit")


def record(
    db: Session,
    event_type: str,
    entity_type: str,
    entity_id: str | None,
    message: str,
    details: dict | None = None,
) -> None:
    db.add(
        AuditEvent(
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            message=message,
            details=details,
        )
    )
    logger.info(message, extra={"event_type": event_type, "entity_type": entity_type, "entity_id": entity_id})


def recent(db: Session, limit: int = 15) -> list[AuditEvent]:
    return list(db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit)))
