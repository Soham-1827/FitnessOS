import datetime as dt

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.enums import Focus, Intensity, WorkoutKind
from app.models.base import Base, CreatedMixin, SourceMixin, enum_column


class Exercise(CreatedMixin, Base):
    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    muscle_group: Mapped[str | None] = mapped_column(String(40))


class Workout(SourceMixin, CreatedMixin, Base):
    __tablename__ = "workouts"
    __table_args__ = (
        CheckConstraint("duration_min IS NULL OR duration_min >= 0", name="duration"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    external_hash: Mapped[str | None] = mapped_column(String(32), unique=True)
    kind: Mapped[WorkoutKind] = mapped_column(enum_column(WorkoutKind))
    name: Mapped[str] = mapped_column(String(120))
    started_at: Mapped[dt.datetime] = mapped_column(index=True)
    duration_min: Mapped[float | None]
    calories: Mapped[float | None]
    distance_km: Mapped[float | None]
    notes: Mapped[str | None] = mapped_column(Text)

    sets: Mapped[list["ExerciseSet"]] = relationship(
        back_populates="workout",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ExerciseSet.set_index",
    )


class ExerciseSet(CreatedMixin, Base):
    __tablename__ = "exercise_sets"
    __table_args__ = (
        CheckConstraint("reps > 0", name="reps"),
        CheckConstraint("weight_kg >= 0", name="weight"),
        CheckConstraint("rpe IS NULL OR rpe BETWEEN 1 AND 10", name="rpe"),
        Index(None, "exercise_id", "workout_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workout_id: Mapped[int] = mapped_column(
        ForeignKey("workouts.id", ondelete="CASCADE"), index=True
    )
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="RESTRICT"))
    set_index: Mapped[int]
    reps: Mapped[int]
    weight_kg: Mapped[float]
    rpe: Mapped[float | None]
    is_warmup: Mapped[bool] = mapped_column(default=False)

    workout: Mapped[Workout] = relationship(back_populates="sets")
    exercise: Mapped[Exercise] = relationship(lazy="joined")


class PlannedDay(Base):
    """Weekly training template: what 'today's workout' means before any adjustment."""

    __tablename__ = "training_plan"
    __table_args__ = (CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday"),)

    weekday: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(80))
    focus: Mapped[Focus] = mapped_column(enum_column(Focus))
    intensity: Mapped[Intensity] = mapped_column(enum_column(Intensity))
