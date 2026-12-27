from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.orm import Session

from app.schemas.gym import (
    ExerciseProgress,
    ExerciseSummary,
    GymSummary,
    PlannedSession,
    SetIn,
    WorkoutIn,
    WorkoutOut,
)


def summary(db: Session, now: datetime) -> GymSummary:
    """Last 8 ISO weeks, oldest first, empty weeks included."""
    raise NotImplementedError


def list_workouts(db: Session, limit: int, offset: int) -> tuple[list[WorkoutOut], int]:
    """Newest first."""
    raise NotImplementedError


def get_workout(db: Session, workout_id: int) -> WorkoutOut:
    raise NotImplementedError


def create_workout(db: Session, body: WorkoutIn, now: datetime) -> WorkoutOut:
    raise NotImplementedError


def add_sets(db: Session, workout_id: int, sets: Sequence[SetIn]) -> WorkoutOut:
    raise NotImplementedError


def delete_workout(db: Session, workout_id: int) -> None:
    raise NotImplementedError


def delete_set(db: Session, set_id: int) -> None:
    raise NotImplementedError


def list_exercises(db: Session) -> list[ExerciseSummary]:
    """Most recently trained first."""
    raise NotImplementedError


def exercise_progress(db: Session, exercise_id: int) -> ExerciseProgress:
    """Sessions oldest first."""
    raise NotImplementedError


def get_plan(db: Session) -> list[PlannedSession]:
    """Seven days, Monday first. Seeds a default template on first use."""
    raise NotImplementedError


def save_plan(db: Session, plan: Sequence[PlannedSession]) -> list[PlannedSession]:
    raise NotImplementedError
