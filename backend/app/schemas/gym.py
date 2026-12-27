import datetime as dt
from typing import Annotated

from pydantic import Field

from app.enums import Focus, Intensity, OverloadStatus, Source, WorkoutKind
from app.schemas.common import AwareDatetime, Notes, Payload, Schema, ShortText, Storable


class SetIn(Payload):
    exercise: Annotated[str, Field(min_length=1, max_length=80), Storable]
    reps: int = Field(gt=0, le=1000)
    weight_kg: float = Field(default=0, ge=0, le=1000)
    rpe: float | None = Field(default=None, ge=1, le=10)
    is_warmup: bool = False


class WorkoutIn(Payload):
    name: ShortText
    kind: WorkoutKind = WorkoutKind.STRENGTH
    started_at: AwareDatetime | None = None
    duration_min: float | None = Field(default=None, ge=0, le=1440)
    distance_km: float | None = Field(default=None, ge=0, le=1000)
    calories: float | None = Field(default=None, ge=0, le=20_000)
    notes: Notes | None = None
    sets: list[SetIn] = Field(default_factory=list, max_length=200)


class SetsIn(Payload):
    sets: Annotated[list[SetIn], Field(min_length=1, max_length=200)]


class SetOut(Schema):
    id: int
    set_index: int
    reps: int
    weight_kg: float
    rpe: float | None
    is_warmup: bool


class Overload(Schema):
    """This session against the previous one for the same exercise."""

    status: OverloadStatus
    previous_date: dt.date | None
    volume_delta_kg: float | None
    volume_delta_pct: float | None
    top_weight_delta_kg: float | None
    e1rm_delta_kg: float | None
    reps_delta: int | None


class NextTarget(Schema):
    weight_kg: float
    reps: int
    reason: str


class ExerciseBlock(Schema):
    exercise_id: int
    name: str
    sets: list[SetOut]
    volume_kg: float
    top_weight_kg: float
    e1rm_kg: float
    total_reps: int
    overload: Overload


class WorkoutOut(Schema):
    id: int
    kind: WorkoutKind
    name: str
    date: dt.date
    started_at: dt.datetime
    duration_min: float | None
    calories: float | None
    distance_km: float | None
    notes: str | None
    source: Source
    volume_kg: float
    exercises: list[ExerciseBlock]


class ExerciseSummary(Schema):
    id: int
    name: str
    muscle_group: str | None
    sessions: int
    last_date: dt.date | None
    last_top_weight_kg: float | None
    best_e1rm_kg: float | None
    status: OverloadStatus | None
    next_target: NextTarget | None


class ExerciseSession(Schema):
    workout_id: int
    date: dt.date
    volume_kg: float
    top_weight_kg: float
    e1rm_kg: float
    total_reps: int
    working_sets: int


class ExerciseProgress(Schema):
    exercise: ExerciseSummary
    sessions: list[ExerciseSession]


class WeekVolume(Schema):
    week_start: dt.date
    volume_kg: float
    sessions: int


class GymSummary(Schema):
    sessions_this_week: int
    sessions_target: int
    volume_this_week_kg: float
    volume_last_week_kg: float
    load_ratio: float | None
    weeks: list[WeekVolume]


class PlannedSession(Schema):
    weekday: int = Field(ge=0, le=6, description="0 is Monday")
    name: ShortText
    focus: Focus
    intensity: Intensity
