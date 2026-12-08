from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.timestamps import TimestampMixin


class Goal(TimestampMixin, Base):
    __tablename__ = "goal"
    __table_args__ = (
        CheckConstraint("status IN ('active','completed','archived')", name="ck_goal_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    area_id: Mapped[int | None] = mapped_column(ForeignKey("area.id"))
    target_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), server_default="active", index=True)


class Project(TimestampMixin, Base):
    __tablename__ = "project"
    __table_args__ = (
        CheckConstraint("status IN ('active','completed','archived')", name="ck_project_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    area_id: Mapped[int | None] = mapped_column(ForeignKey("area.id"))
    goal_id: Mapped[int | None] = mapped_column(ForeignKey("goal.id"))
    target_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), server_default="active", index=True)


class Task(TimestampMixin, Base):
    __tablename__ = "task"
    __table_args__ = (
        CheckConstraint(
            "status IN ('todo','in_progress','blocked','done','cancelled')",
            name="ck_task_status",
        ),
        CheckConstraint("priority BETWEEN 1 AND 4", name="ck_task_priority"),
        CheckConstraint(
            "estimate_source IS NULL OR estimate_source IN "
            "('user','ai_suggested','default_assumption')",
            name="ck_task_estimate_source",
        ),
        CheckConstraint(
            "(estimate_minutes IS NULL) = (estimate_source IS NULL)",
            name="ck_task_estimate_pair",
        ),
        CheckConstraint("due_confirmed = 0 OR due_at IS NOT NULL", name="ck_task_due_confirmed"),
        CheckConstraint(
            "created_via IN ('manual','approved_candidate','approved_proposal')",
            name="ck_task_created_via",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    area_id: Mapped[int | None] = mapped_column(ForeignKey("area.id"))
    project_id: Mapped[int | None] = mapped_column(ForeignKey("project.id"))
    goal_id: Mapped[int | None] = mapped_column(ForeignKey("goal.id"))
    status: Mapped[str] = mapped_column(String(16), server_default="todo", index=True)
    priority: Mapped[int] = mapped_column(Integer, server_default="2")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    due_confirmed: Mapped[bool] = mapped_column(Boolean, server_default=false())
    estimate_minutes: Mapped[int | None] = mapped_column(Integer)
    estimate_source: Mapped[str | None] = mapped_column(String(24))
    created_via: Mapped[str] = mapped_column(String(24))


class TaskSourceLink(TimestampMixin, Base):
    __tablename__ = "task_source_link"
    __table_args__ = (
        UniqueConstraint("candidate_id", name="uq_task_source_candidate"),
        CheckConstraint("json_type(locator) = 'object'", name="ck_task_source_locator"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id"))
    source_item_id: Mapped[int] = mapped_column(ForeignKey("source_item.id"))
    candidate_id: Mapped[int | None] = mapped_column(ForeignKey("candidate.id"))
    locator: Mapped[dict] = mapped_column(JSON)
    evidence_text: Mapped[str] = mapped_column(Text)


class Proposal(TimestampMixin, Base):
    __tablename__ = "proposal"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('create_task','update_task','delete_record','new_schedule','replan',"
            "'create_goal','calendar_write','send_message','other')",
            name="ck_proposal_kind",
        ),
        CheckConstraint("tier IN (1,2)", name="ck_proposal_tier"),
        CheckConstraint(
            "status IN ('pending','approved','rejected','expired','applied','failed')",
            name="ck_proposal_status",
        ),
        CheckConstraint(
            "created_by IN ('system','assistant','user')", name="ck_proposal_created_by"
        ),
        UniqueConstraint("candidate_id", name="uq_proposal_candidate"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int | None] = mapped_column(ForeignKey("candidate.id"))
    kind: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(16), server_default="pending", index=True)
    tier: Mapped[int] = mapped_column(Integer)
    summary: Mapped[str] = mapped_column(String(500))
    rationale: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSON)
    before_snapshot: Mapped[dict | None] = mapped_column(JSON)
    created_by: Mapped[str] = mapped_column(String(16))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(Text)
