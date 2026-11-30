from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog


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
