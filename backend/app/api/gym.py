from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import Db, Now, PathId
from app.schemas.common import Deleted, Envelope, Meta
from app.schemas.gym import (
    ExerciseProgress,
    ExerciseSummary,
    GymSummary,
    PlannedSession,
    SetsIn,
    WorkoutIn,
    WorkoutOut,
)
from app.services import gym

router = APIRouter(tags=["gym"])


@router.get("/gym/summary")
def gym_summary(db: Db, now: Now) -> Envelope[GymSummary]:
    return Envelope(data=gym.summary(db, now))


@router.get("/workouts")
def list_workouts(
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Envelope[list[WorkoutOut]]:
    rows, total = gym.list_workouts(db, limit, offset)
    return Envelope(data=rows, meta=Meta(total=total, limit=limit, offset=offset))


@router.get("/workouts/{workout_id}")
def get_workout(workout_id: PathId, db: Db) -> Envelope[WorkoutOut]:
    return Envelope(data=gym.get_workout(db, workout_id))


@router.post("/workouts", status_code=201)
def create_workout(body: WorkoutIn, db: Db, now: Now) -> Envelope[WorkoutOut]:
    return Envelope(data=gym.create_workout(db, body, now))


@router.post("/workouts/{workout_id}/sets", status_code=201)
def add_sets(workout_id: PathId, body: SetsIn, db: Db) -> Envelope[WorkoutOut]:
    return Envelope(data=gym.add_sets(db, workout_id, body.sets))


@router.delete("/workouts/{workout_id}")
def delete_workout(workout_id: PathId, db: Db) -> Envelope[Deleted]:
    gym.delete_workout(db, workout_id)
    return Envelope(data=Deleted(deleted=1))


@router.delete("/sets/{set_id}")
def delete_set(set_id: PathId, db: Db) -> Envelope[Deleted]:
    gym.delete_set(db, set_id)
    return Envelope(data=Deleted(deleted=1))


@router.get("/exercises")
def list_exercises(db: Db) -> Envelope[list[ExerciseSummary]]:
    return Envelope(data=gym.list_exercises(db))


@router.get("/exercises/{exercise_id}/progress")
def exercise_progress(exercise_id: PathId, db: Db) -> Envelope[ExerciseProgress]:
    return Envelope(data=gym.exercise_progress(db, exercise_id))


@router.get("/plan")
def get_plan(db: Db) -> Envelope[list[PlannedSession]]:
    return Envelope(data=gym.get_plan(db))


@router.put("/plan")
def save_plan(body: list[PlannedSession], db: Db) -> Envelope[list[PlannedSession]]:
    """Replace the weekly template. Needs exactly one entry for each weekday 0 to 6."""
    return Envelope(data=gym.save_plan(db, body))
