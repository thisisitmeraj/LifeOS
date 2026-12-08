from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Double, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.timestamps import TimestampMixin


class ExtractionRun(Base):
    __tablename__ = "extraction_run"
    __table_args__ = (
        CheckConstraint("status IN ('completed','failed')", name="ck_extraction_run_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_item_id: Mapped[int] = mapped_column(ForeignKey("source_item.id"))
    pipeline_version: Mapped[str] = mapped_column(String(40))
    ai_provider: Mapped[str | None] = mapped_column(String(40))
    model: Mapped[str | None] = mapped_column(String(100))
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), server_default="completed")
    error: Mapped[str | None] = mapped_column(Text)


class Candidate(TimestampMixin, Base):
    __tablename__ = "candidate"
    __table_args__ = (
        CheckConstraint("type IN ('task','deadline','event')", name="ck_candidate_type"),
        CheckConstraint(
            "status IN ('pending','accepted','rejected','merged','superseded')",
            name="ck_candidate_status",
        ),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_candidate_confidence"),
        CheckConstraint("json_type(payload) = 'object'", name="ck_candidate_payload"),
        CheckConstraint("json_type(locator) = 'object'", name="ck_candidate_locator"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    extraction_run_id: Mapped[int] = mapped_column(ForeignKey("extraction_run.id"))
    source_item_id: Mapped[int] = mapped_column(ForeignKey("source_item.id"), index=True)
    type: Mapped[str] = mapped_column(String(16))
    payload: Mapped[dict] = mapped_column(JSON)
    evidence_text: Mapped[str] = mapped_column(Text)
    locator: Mapped[dict] = mapped_column(JSON)
    confidence: Mapped[float] = mapped_column(Double)
    status: Mapped[str] = mapped_column(String(16), server_default="pending", index=True)


class Conflict(TimestampMixin, Base):
    __tablename__ = "conflict"
    __table_args__ = (
        CheckConstraint(
            "type IN ('deadline_mismatch','duplicate_suspect','availability_clash','missing_info')",
            name="ck_conflict_type",
        ),
        CheckConstraint(
            "status IN ('open','resolved_by_user','dismissed')", name="ck_conflict_status"
        ),
        CheckConstraint("json_type(candidate_ids) = 'array'", name="ck_conflict_candidate_ids"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(32))
    candidate_ids: Mapped[list[int]] = mapped_column(JSON)
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), server_default="open", index=True)
    resolution_note: Mapped[str | None] = mapped_column(Text)
