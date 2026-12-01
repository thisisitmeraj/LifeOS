from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.timestamps import TimestampMixin


class Profile(TimestampMixin, Base):
    __tablename__ = "profile"
    __table_args__ = (CheckConstraint("id = 1", name="ck_profile_singleton"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    timezone: Mapped[str] = mapped_column(String(128))
    locale: Mapped[str] = mapped_column(String(35))
    max_daily_study_hours: Mapped[float | None] = mapped_column(Float)
    buffer_minutes: Mapped[int | None]


class RecoverableRecord(TimestampMixin):
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Area(RecoverableRecord, Base):
    __tablename__ = "area"
    __table_args__ = (
        CheckConstraint("type IN ('academic','professional','personal')", name="ck_area_type"),
    )
    name: Mapped[str] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(12))
    color: Mapped[str] = mapped_column(String(7))
    active: Mapped[bool] = mapped_column(Boolean)


class AvailabilityRule(RecoverableRecord, Base):
    __tablename__ = "availability_rule"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_rule_weekday"),
        CheckConstraint("start_time < end_time", name="ck_rule_time_range"),
        CheckConstraint("valid_from <= valid_to", name="ck_rule_date_range"),
        CheckConstraint("kind IN ('available','busy_fixed')", name="ck_rule_kind"),
    )
    weekday: Mapped[int]
    start_time: Mapped[str] = mapped_column(String(5))
    end_time: Mapped[str] = mapped_column(String(5))
    kind: Mapped[str] = mapped_column(String(12))
    area_id: Mapped[int | None] = mapped_column(ForeignKey("area.id"))
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)


class AvailabilityException(RecoverableRecord, Base):
    __tablename__ = "availability_exception"
    __table_args__ = (
        CheckConstraint("start_date <= end_date", name="ck_exception_date_range"),
        CheckConstraint("kind IN ('unavailable','extra_available')", name="ck_exception_kind"),
    )
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(15))
    reason: Mapped[str] = mapped_column(String(500))
