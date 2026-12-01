from datetime import UTC, date, datetime

from fastapi import HTTPException
from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app.db.models import Area, AvailabilityException, AvailabilityRule, Profile
from app.scheduling.availability import free_slots
from app.schemas.profile import Form
from app.services.audit import write_audit_entry

type Record = Profile | Area | AvailabilityRule | AvailabilityException
type Collection = type[Area | AvailabilityRule | AvailabilityException]


def serialize(row: Record) -> dict:
    values = {}
    for column in row.__table__.columns:
        value = getattr(row, column.name)
        if isinstance(value, datetime):
            value = value.replace(tzinfo=UTC).isoformat()
        elif isinstance(value, date):
            value = value.isoformat()
        values[column.name] = value
    return values


def get_profile(db: Session) -> dict | None:
    row = db.get(Profile, 1)
    return serialize(row) if row else None


def list_records(db: Session, model: Collection, include_deleted: bool) -> list[dict]:
    query = select(model).order_by(model.id)
    if not include_deleted:
        query = query.where(model.deleted_at.is_(None))
    return [serialize(row) for row in db.scalars(query)]


def find_record(db: Session, model: Collection, row_id: int, deleted: bool = False) -> Record:
    row = db.get(model, row_id)
    if row is None or (row.deleted_at is not None) != deleted:
        raise HTTPException(404, "Record not found.")
    return row


def check_consistency(db: Session, row: Record) -> None:
    if isinstance(row, AvailabilityRule) and row.area_id is not None:
        area = db.get(Area, row.area_id)
        if area is None or area.deleted_at is not None:
            raise HTTPException(409, "Choose an existing area.")
    if isinstance(row, AvailabilityException):
        conflicting = select(AvailabilityException.id).where(
            AvailabilityException.deleted_at.is_(None),
            AvailabilityException.kind != row.kind,
            AvailabilityException.start_date <= row.end_date,
            AvailabilityException.end_date >= row.start_date,
        )
        if row.id is not None:
            conflicting = conflicting.where(AvailabilityException.id != row.id)
        if db.scalar(conflicting.limit(1)) is not None:
            raise HTTPException(409, "An overlapping exception marks these dates differently.")


def finish_change(db: Session, row: Record, before: dict | None, action: str) -> dict:
    db.flush()
    after = serialize(row)
    write_audit_entry(
        db,
        actor="user",
        action=action,
        entity_type=row.__tablename__,
        entity_id=row.id,
        before=before,
        after=after,
        details={"source": "manual"},
    )
    db.commit()
    return after


def save_record(db: Session, model: type[Record], form: Form, row_id: int | None = None) -> dict:
    # Serialize read/check/write with concurrent deletes, restores and exception edits.
    db.execute(text("BEGIN IMMEDIATE"))
    if model is Profile:
        row = db.get(Profile, 1)
    elif row_id is not None:
        row = find_record(db, model, row_id)
    else:
        row = None
    before = serialize(row) if row else None
    if row is None:
        row = model(**form.model_dump())
        if model is Profile:
            row.id = 1
        db.add(row)
    else:
        for field, value in form.model_dump().items():
            setattr(row, field, value)
    with db.no_autoflush:
        check_consistency(db, row)
    return finish_change(db, row, before, "update" if before else "create")


def change_deleted(db: Session, model: Collection, row_id: int, *, restore: bool) -> dict:
    db.execute(text("BEGIN IMMEDIATE"))
    row = find_record(db, model, row_id, deleted=restore)
    before = serialize(row)
    if restore:
        check_consistency(db, row)
    elif isinstance(row, Area):
        refs = select(AvailabilityRule.id).where(
            AvailabilityRule.area_id == row.id, AvailabilityRule.deleted_at.is_(None)
        )
        if db.scalar(refs.limit(1)) is not None:
            raise HTTPException(409, "Remove or reassign this area's availability rules first.")
    row.deleted_at = None if restore else datetime.now(UTC)
    return finish_change(db, row, before, "restore" if restore else "delete")


def _minutes(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def day_availability(db: Session, day: date) -> dict:
    # Read both lists from the same SQLite snapshot.
    db.execute(text("BEGIN"))
    rules = db.scalars(
        select(AvailabilityRule)
        .outerjoin(Area)
        .where(
            AvailabilityRule.deleted_at.is_(None),
            AvailabilityRule.weekday == day.weekday(),
            or_(AvailabilityRule.valid_from.is_(None), AvailabilityRule.valid_from <= day),
            or_(AvailabilityRule.valid_to.is_(None), AvailabilityRule.valid_to >= day),
            or_(AvailabilityRule.area_id.is_(None), Area.active.is_(True)),
        )
    )
    kinds = set(
        db.scalars(
            select(AvailabilityException.kind).where(
                AvailabilityException.deleted_at.is_(None),
                AvailabilityException.start_date <= day,
                AvailabilityException.end_date >= day,
            )
        )
    )
    windows = {"available": [], "busy_fixed": []}
    for rule in rules:
        windows[rule.kind].append((_minutes(rule.start_time), _minutes(rule.end_time)))
    slots = free_slots(
        windows["available"],
        windows["busy_fixed"],
        unavailable="unavailable" in kinds,
        extra_available="extra_available" in kinds,
    )
    return {
        "date": day,
        "slots": [
            {
                "start_time": f"{start // 60:02d}:{start % 60:02d}",
                "end_time": f"{end // 60:02d}:{end % 60:02d}",
            }
            for start, end in slots
        ],
    }
