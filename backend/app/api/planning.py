from datetime import UTC, date, datetime, time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select

from app.api.system import Database
from app.db.models import Goal, Project, Task
from app.services import planning

router = APIRouter(prefix="/api/v1")
RowId = Annotated[int, Path(gt=0, le=2**63 - 1)]
Title = Annotated[str, Field(min_length=1, max_length=200)]
Description = Annotated[str | None, Field(max_length=10000)]
AreaId = Annotated[int | None, Field(gt=0, le=2**63 - 1, strict=True)]
RelatedId = Annotated[int | None, Field(gt=0, le=2**63 - 1, strict=True)]
EstimateMinutes = Annotated[int | None, Field(gt=0, le=10080, strict=True)]


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class GoalForm(Form):
    title: Title
    description: Description = None
    target_date: date | None = None
    area_id: AreaId = None
    status: Literal["active", "completed", "archived"] = "active"


class GoalPatch(Form):
    title: Title | None = None
    description: Description = None
    target_date: date | None = None
    area_id: AreaId = None
    status: Literal["active", "completed", "archived"] | None = None

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        if any(
            getattr(self, field) is None for field in self.model_fields_set & {"title", "status"}
        ):
            raise ValueError("Title and status cannot be null.")
        return self


class ProjectForm(GoalForm):
    goal_id: RelatedId = None


class ProjectPatch(Form):
    title: Title | None = None
    description: Description = None
    target_date: date | None = None
    area_id: AreaId = None
    goal_id: RelatedId = None
    status: Literal["active", "completed", "archived"] | None = None

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        if any(
            getattr(self, field) is None for field in self.model_fields_set & {"title", "status"}
        ):
            raise ValueError("Title and status cannot be null.")
        return self


def normalize_due_at(value):
    if isinstance(value, date) and not isinstance(value, datetime):
        return datetime.combine(value, time.min, tzinfo=UTC)
    if isinstance(value, str) and len(value) == 10:
        try:
            return datetime.combine(date.fromisoformat(value), time.min, tzinfo=UTC)
        except ValueError:
            return value
    return value


class TaskForm(Form):
    title: Title
    description: Description = None
    area_id: AreaId = None
    project_id: RelatedId = None
    goal_id: RelatedId = None
    status: Literal["todo", "in_progress", "blocked", "done", "cancelled"] = "todo"
    priority: Annotated[int, Field(ge=1, le=4, strict=True)] = 2
    due_at: datetime | None = None
    due_confirmed: bool = Field(default=False, strict=True)
    estimate_minutes: EstimateMinutes = None
    estimate_source: Literal["user", "ai_suggested", "default_assumption"] | None = None

    @field_validator("due_at", mode="before")
    @classmethod
    def date_only_at_utc_midnight(cls, value):
        return normalize_due_at(value)

    @field_validator("due_at")
    @classmethod
    def require_timezone(cls, value):
        if value is not None and value.tzinfo is None:
            raise ValueError("Due timestamps require a UTC offset.")
        return value


class TaskPatch(Form):
    title: Title | None = None
    description: Description = None
    area_id: AreaId = None
    project_id: RelatedId = None
    goal_id: RelatedId = None
    status: Literal["todo", "in_progress", "blocked", "done", "cancelled"] | None = None
    priority: Annotated[int | None, Field(default=None, ge=1, le=4, strict=True)] = None
    due_at: datetime | None = None
    due_confirmed: bool | None = Field(default=None, strict=True)
    estimate_minutes: EstimateMinutes = None
    estimate_source: Literal["user", "ai_suggested", "default_assumption"] | None = None

    @field_validator("due_at", mode="before")
    @classmethod
    def date_only_at_utc_midnight(cls, value):
        return normalize_due_at(value)

    @field_validator("due_at")
    @classmethod
    def require_timezone(cls, value):
        if value is not None and value.tzinfo is None:
            raise ValueError("Due timestamps require a UTC offset.")
        return value

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        required = {"title", "status", "priority", "due_confirmed"}
        if any(getattr(self, field) is None for field in self.model_fields_set & required):
            raise ValueError("Task title, status, priority and due confirmation cannot be null.")
        return self


@router.get("/goals")
def list_goals(db: Database) -> list[dict]:
    return planning.list_records(db, Goal)


@router.post("/goals", status_code=status.HTTP_201_CREATED)
def create_goal(form: GoalForm, db: Database) -> dict:
    return planning.save_goal(db, form.model_dump())


@router.get("/goals/{goal_id}")
def get_goal(goal_id: RowId, db: Database) -> dict:
    return planning.serialize(planning.get_record(db, Goal, goal_id))


@router.patch("/goals/{goal_id}")
def update_goal(goal_id: RowId, form: GoalPatch, db: Database) -> dict:
    if not form.model_fields_set:
        raise HTTPException(422, "Supply at least one field to update.")
    return planning.save_goal(db, form.model_dump(exclude_unset=True), goal_id)


@router.delete("/goals/{goal_id}")
def archive_goal(goal_id: RowId, db: Database) -> dict:
    return planning.retire_record(db, Goal, goal_id)


@router.get("/projects")
def list_projects(db: Database) -> list[dict]:
    return planning.list_records(db, Project)


@router.post("/projects", status_code=status.HTTP_201_CREATED)
def create_project(form: ProjectForm, db: Database) -> dict:
    return planning.save_project(db, form.model_dump())


@router.get("/projects/{project_id}")
def get_project(project_id: RowId, db: Database) -> dict:
    return planning.serialize(planning.get_record(db, Project, project_id))


@router.patch("/projects/{project_id}")
def update_project(project_id: RowId, form: ProjectPatch, db: Database) -> dict:
    if not form.model_fields_set:
        raise HTTPException(422, "Supply at least one field to update.")
    return planning.save_project(db, form.model_dump(exclude_unset=True), project_id)


@router.delete("/projects/{project_id}")
def archive_project(project_id: RowId, db: Database) -> dict:
    return planning.retire_record(db, Project, project_id)


@router.get("/tasks")
def list_tasks(db: Database) -> list[dict]:
    return [planning.task_result(db, row) for row in db.scalars(select(Task).order_by(Task.id))]


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_task(form: TaskForm, db: Database) -> dict:
    return planning.save_task(db, form.model_dump())


@router.get("/tasks/{task_id}")
def get_task(task_id: RowId, db: Database) -> dict:
    return planning.task_result(db, planning.get_record(db, Task, task_id))


@router.patch("/tasks/{task_id}")
def update_task(task_id: RowId, form: TaskPatch, db: Database) -> dict:
    if not form.model_fields_set:
        raise HTTPException(422, "Supply at least one field to update.")
    return planning.save_task(db, form.model_dump(exclude_unset=True), task_id)


@router.delete("/tasks/{task_id}")
def cancel_task(task_id: RowId, db: Database) -> dict:
    return planning.retire_record(db, Task, task_id)
