import datetime as dt

from sqlalchemy import CheckConstraint, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedMixin, SourceMixin


class WaterLog(SourceMixin, CreatedMixin, Base):
    __tablename__ = "water_logs"
    __table_args__ = (CheckConstraint("amount_ml > 0", name="amount"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    logged_at: Mapped[dt.datetime] = mapped_column(index=True)
    amount_ml: Mapped[int]


class MealLog(SourceMixin, CreatedMixin, Base):
    __tablename__ = "meal_logs"
    __table_args__ = (CheckConstraint("calories >= 0", name="calories"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    logged_at: Mapped[dt.datetime] = mapped_column(index=True)
    description: Mapped[str] = mapped_column(String(200))
    calories: Mapped[int]
    protein_g: Mapped[float | None]
    carbs_g: Mapped[float | None]
    fat_g: Mapped[float | None]


class DailyCheckin(SourceMixin, Base):
    __tablename__ = "daily_checkins"
    __table_args__ = (
        CheckConstraint("energy BETWEEN 1 AND 5", name="energy"),
        CheckConstraint("soreness BETWEEN 1 AND 5", name="soreness"),
        CheckConstraint("adherence BETWEEN 1 AND 5", name="adherence"),
    )

    date: Mapped[dt.date] = mapped_column(primary_key=True)
    energy: Mapped[int]
    soreness: Mapped[int]
    adherence: Mapped[int]
    notes: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[dt.datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
