import sqlite3
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import config
from app.db.session import get_db
from app.services.audit import list_audit_entries, write_audit_entry
from app.services.system import backup_database, system_status

router = APIRouter(prefix="/api/v1")
Database = Annotated[Session, Depends(get_db)]


@router.get("/system/status")
def status(db: Database) -> dict:
    return system_status(db, config.DATA_DIR)


@router.post("/system/backup", status_code=201)
def backup(db: Database) -> dict[str, str]:
    try:
        filename = backup_database(config.DATABASE_PATH, config.DATA_DIR)
    except FileNotFoundError:
        raise HTTPException(404, "No database exists yet.") from None
    except (OSError, RuntimeError, sqlite3.Error):
        raise HTTPException(503, "Could not create a verified backup.") from None
    try:
        write_audit_entry(
            db,
            actor="user",
            action="backup",
            entity_type="system",
            details={"filename": filename, "source": "manual"},
        )
        db.commit()
    except Exception:
        (config.DATA_DIR / "backups" / filename).unlink(missing_ok=True)
        raise
    return {"filename": filename}


@router.get("/audit")
def audit(
    db: Database,
    entity: str | None = None,
    start: Annotated[datetime | None, Query(alias="from")] = None,
    end: Annotated[datetime | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
) -> list[dict]:
    if any(value and value.tzinfo is None for value in (start, end)) or (
        start and end and start > end
    ):
        raise HTTPException(422, "Supply an ordered range of timestamps with UTC offsets.")
    entries = list_audit_entries(db, entity, start, end, limit, offset)
    return [
        {
            "id": row.id,
            "timestamp": row.timestamp.replace(tzinfo=UTC),
            "actor": row.actor,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "before": row.before,
            "after": row.after,
            "proposal_id": row.proposal_id,
            "source_item_id": row.source_item_id,
            "details": row.details,
        }
        for row in entries
    ]
