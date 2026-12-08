from collections.abc import Mapping
from datetime import UTC, date, datetime, time

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.models import Area, Goal, Project, SourceItem, Task, TaskSourceLink
from app.services.audit import write_audit_entry

Record = Goal | Project | Task
TASK_FIELDS = {
    "title",
    "description",
    "area_id",
    "project_id",
    "goal_id",
    "status",
    "priority",
    "due_at",
    "due_confirmed",
    "estimate_minutes",
    "estimate_source",
}


def serialize(row: Record) -> dict:
    result = {}
    for column in row.__table__.columns:
        value = getattr(row, column.name)
        if isinstance(value, datetime):
            value = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
            value = value.isoformat()
        elif isinstance(value, date):
            value = value.isoformat()
        result[column.name] = value
    return result


def get_record(db: Session, model: type[Record], row_id: int) -> Record:
    row = db.get(model, row_id)
    if row is None:
        raise HTTPException(404, "Record not found.")
    return row


def list_records(db: Session, model: type[Record]) -> list[dict]:
    return [serialize(row) for row in db.scalars(select(model).order_by(model.id))]


def task_result(db: Session, row: Task) -> dict:
    result = serialize(row)
    result["source_links"] = [
        {
            "source_item_id": link.source_item_id,
            "candidate_id": link.candidate_id,
            "locator": link.locator,
            "evidence_text": link.evidence_text,
        }
        for link in db.scalars(
            select(TaskSourceLink)
            .join(SourceItem, TaskSourceLink.source_item_id == SourceItem.id)
            .where(
                TaskSourceLink.task_id == row.id,
                SourceItem.status == "processed",
            )
            .order_by(TaskSourceLink.id)
        )
    ]
    return result


def _require_active(db: Session, model: type, row_id: int, label: str, require_active: bool = True):
    row = db.get(model, row_id)
    if (
        row is None
        or (
            require_active
            and isinstance(row, Area)
            and (row.deleted_at is not None or not row.active)
        )
        or (require_active and isinstance(row, (Goal, Project)) and row.status != "active")
    ):
        raise HTTPException(409, f"Choose an {'active' if require_active else 'existing'} {label}.")
    return row


def _validate_related(
    db: Session, row: Record, active_relationships: set[str] | None = None
) -> None:
    with db.no_autoflush:
        if row.area_id is not None:
            _require_active(
                db,
                Area,
                row.area_id,
                "area",
                active_relationships is None or "area_id" in active_relationships,
            )
        if isinstance(row, Project) and row.goal_id is not None:
            _require_active(
                db,
                Goal,
                row.goal_id,
                "goal",
                active_relationships is None or "goal_id" in active_relationships,
            )
        if isinstance(row, Task):
            goal = (
                _require_active(
                    db,
                    Goal,
                    row.goal_id,
                    "goal",
                    active_relationships is None or "goal_id" in active_relationships,
                )
                if row.goal_id
                else None
            )
            project = (
                _require_active(
                    db,
                    Project,
                    row.project_id,
                    "project",
                    active_relationships is None or "project_id" in active_relationships,
                )
                if row.project_id
                else None
            )
            if project and project.goal_id and goal and project.goal_id != goal.id:
                raise HTTPException(409, "The task goal must match its project goal.")
            if row.due_confirmed and row.due_at is None:
                raise HTTPException(422, "A confirmed due date is required.")
            if (row.estimate_minutes is None) != (row.estimate_source is None):
                raise HTTPException(422, "Estimate and estimate source must be supplied together.")


def _manual_save(db: Session, model: type[Record], data: Mapping[str, object], row_id=None) -> dict:
    db.execute(text("BEGIN IMMEDIATE"))
    row = get_record(db, model, row_id) if row_id is not None else None
    before = serialize(row) if row else None
    active_relationships = (
        None
        if row is None
        else {
            name
            for name in ("area_id", "goal_id")
            if name in data and data[name] != getattr(row, name)
        }
    )
    if row is None:
        row = model(**data)
        db.add(row)
    else:
        for name, value in data.items():
            setattr(row, name, value)
    _validate_related(db, row, active_relationships)
    db.flush()
    after = serialize(row)
    write_audit_entry(
        db,
        actor="user",
        action="manual_update" if before else "manual_create",
        entity_type=row.__tablename__,
        entity_id=row.id,
        before=before,
        after=after,
        details={"source": "manual"},
    )
    db.commit()
    return after


def save_goal(db: Session, data: Mapping[str, object], goal_id: int | None = None) -> dict:
    return _manual_save(db, Goal, data, goal_id)


def save_project(db: Session, data: Mapping[str, object], project_id: int | None = None) -> dict:
    return _manual_save(db, Project, data, project_id)


def retire_record(db: Session, model: type[Record], row_id: int) -> dict:
    db.execute(text("BEGIN IMMEDIATE"))
    row = get_record(db, model, row_id)
    before = serialize(row)
    row.status = "cancelled" if isinstance(row, Task) else "archived"
    db.flush()
    after = serialize(row)
    write_audit_entry(
        db,
        actor="user",
        action="manual_retire",
        entity_type=row.__tablename__,
        entity_id=row.id,
        before=before,
        after=after,
        details={"source": "manual"},
    )
    db.commit()
    return task_result(db, row) if isinstance(row, Task) else after


def _task_data(data: Mapping[str, object], created_via: str) -> dict:
    if set(data) - TASK_FIELDS:
        raise ValueError("Unknown task field.")
    title = data.get("title")
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise HTTPException(422, "Enter a task title.")
    description = data.get("description")
    if description is not None and (not isinstance(description, str) or len(description) > 10000):
        raise HTTPException(422, "Enter a valid task description.")
    values = {
        "title": title.strip(),
        "description": description,
        "area_id": data.get("area_id"),
        "project_id": data.get("project_id"),
        "goal_id": data.get("goal_id"),
        "status": data.get("status", "todo"),
        "priority": data.get("priority", 2),
        "due_at": data.get("due_at"),
        "due_confirmed": data.get("due_confirmed", False),
        "estimate_minutes": data.get("estimate_minutes"),
        "estimate_source": data.get("estimate_source"),
        "created_via": created_via,
    }
    due_at = values["due_at"]
    if isinstance(due_at, date) and not isinstance(due_at, datetime):
        values["due_at"] = datetime.combine(due_at, time.min, tzinfo=UTC)
    elif isinstance(due_at, str):
        try:
            parsed = (
                datetime.combine(date.fromisoformat(due_at), time.min, tzinfo=UTC)
                if len(due_at) == 10
                else datetime.fromisoformat(due_at.replace("Z", "+00:00"))
            )
            if parsed.tzinfo is None:
                raise ValueError
            values["due_at"] = parsed.astimezone(UTC)
        except ValueError:
            raise HTTPException(422, "Enter a valid due date.") from None
    elif isinstance(due_at, datetime):
        if due_at.tzinfo is None:
            raise HTTPException(422, "Due timestamps require a UTC offset.")
        values["due_at"] = due_at.astimezone(UTC)
    elif due_at is not None:
        raise HTTPException(422, "Enter a valid due date.")
    if values["status"] not in {"todo", "in_progress", "blocked", "done", "cancelled"}:
        raise HTTPException(422, "Choose a valid task status.")
    if (
        isinstance(values["priority"], bool)
        or not isinstance(values["priority"], int)
        or not 1 <= values["priority"] <= 4
    ):
        raise HTTPException(422, "Priority must be from 1 to 4.")
    for name in ("area_id", "project_id", "goal_id"):
        value = values[name]
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, int) or value <= 0
        ):
            raise HTTPException(422, f"Enter a valid {name}.")
    if not isinstance(values["due_confirmed"], bool):
        raise HTTPException(422, "Due confirmation must be a boolean.")
    estimate = values["estimate_minutes"]
    source = values["estimate_source"]
    if estimate is not None and (
        isinstance(estimate, bool) or not isinstance(estimate, int) or not 1 <= estimate <= 10080
    ):
        raise HTTPException(422, "Estimate must be between 1 and 10080 minutes.")
    if source is not None and source not in {"user", "ai_suggested", "default_assumption"}:
        raise HTTPException(422, "Choose a valid estimate source.")
    return values


def create_task_record(db: Session, data: Mapping[str, object], created_via: str) -> Task:
    if created_via not in {"manual", "approved_candidate", "approved_proposal"}:
        raise ValueError("Invalid task creation source.")
    values = _task_data(data, created_via)
    task = Task(**values)
    _validate_related(db, task)
    db.add(task)
    db.flush()
    return task


def save_task(db: Session, data: Mapping[str, object], task_id: int | None = None) -> dict:
    if task_id is not None:
        db.execute(text("BEGIN IMMEDIATE"))
        current = get_record(db, Task, task_id)
        merged = serialize(current) | dict(data)
        merged.pop("id", None)
        merged.pop("created_at", None)
        merged.pop("updated_at", None)
        values = _task_data(
            {name: merged.get(name) for name in TASK_FIELDS if name in merged},
            current.created_via,
        )
        active_relationships = {
            name
            for name in ("area_id", "goal_id", "project_id")
            if values[name] != getattr(current, name)
        }
        before = serialize(current)
        for name, value in values.items():
            if name != "created_via":
                setattr(current, name, value)
        _validate_related(db, current, active_relationships)
        row = current
    else:
        values = _task_data(data, "manual")
        db.execute(text("BEGIN IMMEDIATE"))
        row = Task(**values)
        _validate_related(db, row)
        db.add(row)
    db.flush()
    after = serialize(row)
    write_audit_entry(
        db,
        actor="user",
        action="manual_update" if task_id is not None else "manual_create",
        entity_type="task",
        entity_id=row.id,
        before=before if task_id is not None else None,
        after=after,
        details={"source": "manual"},
    )
    db.commit()
    return task_result(db, row)
