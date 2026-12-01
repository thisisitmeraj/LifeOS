from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditLog


def list_audit_entries(
    db: Session,
    entity: str | None,
    start: datetime | None,
    end: datetime | None,
    limit: int,
    offset: int,
) -> list[AuditLog]:
    query = select(AuditLog)
    if entity:
        query = query.where(AuditLog.entity_type == entity)
    if start:
        query = query.where(AuditLog.timestamp >= start.astimezone(UTC).replace(tzinfo=None))
    if end:
        query = query.where(AuditLog.timestamp <= end.astimezone(UTC).replace(tzinfo=None))
    return list(db.scalars(query.order_by(AuditLog.id.desc()).limit(limit).offset(offset)))


def write_audit_entry(
    db: Session,
    *,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    before: Any | None = None,
    after: Any | None = None,
    proposal_id: int | None = None,
    source_item_id: int | None = None,
    details: Any | None = None,
) -> AuditLog:
    """Add an audit entry to the current database transaction."""
    entry = AuditLog(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before=before,
        after=after,
        proposal_id=proposal_id,
        source_item_id=source_item_id,
        details=details,
    )

    db.add(entry)
    db.flush()

    return entry
