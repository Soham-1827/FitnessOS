import datetime as dt
from typing import Any

from sqlalchemy import CheckConstraint, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.enums import EventKind, Level
from app.models.base import Base, CreatedMixin, SourceMixin, enum_column


class Event(SourceMixin, CreatedMixin, Base):
    __tablename__ = "events"
    __table_args__ = (CheckConstraint("ends_at IS NULL OR ends_at >= starts_at", name="interval"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    kind: Mapped[EventKind] = mapped_column(enum_column(EventKind))
    starts_at: Mapped[dt.datetime] = mapped_column(index=True)
    ends_at: Mapped[dt.datetime | None]
    intensity: Mapped[Level] = mapped_column(enum_column(Level), default=Level.MEDIUM)
    notes: Mapped[str | None] = mapped_column(Text)


class UserSettings(Base):
    """Targets and thresholds. Single-user app, so exactly one row."""

    __tablename__ = "settings"
    __table_args__ = (CheckConstraint("id = 1", name="singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False, default=1)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    calorie_target: Mapped[int] = mapped_column(default=2400)
    protein_target_g: Mapped[int] = mapped_column(default=150)
    carbs_target_g: Mapped[int] = mapped_column(default=260)
    fat_target_g: Mapped[int] = mapped_column(default=75)
    water_target_ml: Mapped[int] = mapped_column(default=3000)
    steps_target: Mapped[int] = mapped_column(default=9000)
    sleep_target_hours: Mapped[float] = mapped_column(default=8.0)
    weekly_sessions_target: Mapped[int] = mapped_column(default=4)
    resting_calories: Mapped[int] = mapped_column(default=1750)
    target_weight_kg: Mapped[float | None]
    updated_at: Mapped[dt.datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class BriefingCache(Base):
    """Last LLM output per day, reused while the inputs it was written from are unchanged."""

    __tablename__ = "briefings"

    date: Mapped[dt.date] = mapped_column(primary_key=True)
    input_hash: Mapped[str] = mapped_column(String(32))
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB)
    takeaways: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str | None] = mapped_column(String(80))
    error: Mapped[str | None] = mapped_column(Text)
    generated_at: Mapped[dt.datetime] = mapped_column(server_default=func.now())
