"""Read queries and conversions behind the gym views. One query per question, never one per row."""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import date, datetime

from sqlalchemy import Row, Select, distinct, func, select, tuple_
from sqlalchemy.orm import Session

from app.analytics.strength import (
    OverloadResult,
    SessionStats,
    SetRecord,
    compare_sessions,
    session_stats,
)
from app.enums import Source, WorkoutKind
from app.models import ExerciseSet, Workout
from app.schemas.gym import ExerciseBlock, Overload, SetOut, WorkoutOut
from app.time import local_date

# (exercise_id, workout_id)
SessionKey = tuple[int, int]


@dataclass(frozen=True, slots=True)
class ExerciseSessionRow:
    workout_id: int
    workout_name: str
    exercise_id: int
    exercise_name: str
    started_at: datetime
    stats: SessionStats
    sets: tuple[SetRecord, ...]


def working_sessions(
    db: Session,
    tz: str,
    exercise_ids: Iterable[int] | None = None,
    since: datetime | None = None,
    before: datetime | None = None,
) -> dict[int, list[ExerciseSessionRow]]:
    """Every session with working sets, oldest first, keyed by exercise."""
    query = _working_sets()
    if exercise_ids is not None:
        query = query.where(ExerciseSet.exercise_id.in_(list(exercise_ids)))
    if since is not None:
        query = query.where(Workout.started_at >= since)
    if before is not None:
        query = query.where(Workout.started_at < before)
    rows = db.execute(query).all()
    history: dict[int, list[ExerciseSessionRow]] = defaultdict(list)
    for session in _sessions_from(rows, tz):
        history[session.exercise_id].append(session)
    return dict(history)


def previous_sessions(
    db: Session, workouts: Sequence[Workout], tz: str
) -> dict[SessionKey, SessionStats]:
    """The session before each (exercise, workout) shown, whichever page it is on."""
    exercise_ids = {s.exercise_id for workout in workouts for s in workout.sets}
    if not exercise_ids:
        return {}
    sessions = (
        select(ExerciseSet.exercise_id, ExerciseSet.workout_id, Workout.started_at)
        .join(Workout)
        .where(ExerciseSet.exercise_id.in_(exercise_ids), ~ExerciseSet.is_warmup)
        .distinct()
        .subquery()
    )
    ordered = select(
        sessions.c.exercise_id,
        sessions.c.workout_id,
        func.lag(sessions.c.workout_id)
        .over(
            partition_by=sessions.c.exercise_id,
            order_by=(sessions.c.started_at, sessions.c.workout_id),
        )
        .label("previous_id"),
    ).subquery()
    links = db.execute(
        select(ordered).where(
            ordered.c.workout_id.in_([w.id for w in workouts]), ordered.c.previous_id.is_not(None)
        )
    ).all()
    if not links:
        return {}
    wanted = [(link.previous_id, link.exercise_id) for link in links]
    rows = db.execute(
        _working_sets().where(tuple_(ExerciseSet.workout_id, ExerciseSet.exercise_id).in_(wanted))
    ).all()
    stats = {(s.exercise_id, s.workout_id): s.stats for s in _sessions_from(rows, tz)}
    return {
        (link.exercise_id, link.workout_id): stats[link.exercise_id, link.previous_id]
        for link in links
    }


def strength_days(db: Session, since: datetime, tz: str) -> list[tuple[date, float]]:
    """(day, volume) per strength session since a moment.

    The watch and the set log both record the same gym visit. A watch session without sets is
    ignored when a session with sets exists that day.
    """
    volume = func.sum(ExerciseSet.reps * ExerciseSet.weight_kg).filter(~ExerciseSet.is_warmup)
    rows = db.execute(
        select(
            Workout.started_at,
            Workout.source,
            func.coalesce(volume, 0.0).label("volume"),
            func.count(distinct(ExerciseSet.id)).label("sets"),
        )
        .outerjoin(ExerciseSet)
        .where(Workout.kind == WorkoutKind.STRENGTH, Workout.started_at >= since)
        .group_by(Workout.id)
        .order_by(Workout.started_at)
    ).all()
    logged_days = {local_date(row.started_at, tz) for row in rows if row.sets}
    return [
        (day, float(row.volume))
        for row in rows
        for day in [local_date(row.started_at, tz)]
        if row.sets or row.source != Source.APPLE_HEALTH or day not in logged_days
    ]


def workouts_out(db: Session, workouts: Sequence[Workout], tz: str) -> list[WorkoutOut]:
    previous = previous_sessions(db, workouts, tz)
    return [_workout_out(workout, previous, tz) for workout in workouts]


def _workout_out(
    workout: Workout, previous: Mapping[SessionKey, SessionStats], tz: str
) -> WorkoutOut:
    day = local_date(workout.started_at, tz)
    by_exercise: dict[int, list[ExerciseSet]] = defaultdict(list)
    for row in sorted(workout.sets, key=lambda s: (s.set_index, s.id)):
        by_exercise[row.exercise_id].append(row)
    blocks = [
        _block(rows, day, previous.get((exercise_id, workout.id)))
        for exercise_id, rows in by_exercise.items()
    ]
    return WorkoutOut(
        id=workout.id,
        kind=workout.kind,
        name=workout.name,
        date=day,
        started_at=workout.started_at,
        duration_min=rounded(workout.duration_min),
        calories=rounded(workout.calories),
        distance_km=rounded(workout.distance_km),
        notes=workout.notes,
        source=workout.source,
        volume_kg=round(sum(block.volume_kg for block in blocks), 2),
        exercises=blocks,
    )


def _block(rows: Sequence[ExerciseSet], day: date, previous: SessionStats | None) -> ExerciseBlock:
    stats = session_stats(day, [_record(row) for row in rows])
    exercise = rows[0].exercise
    if stats is None:  # Warm-up sets only: nothing to compare yet.
        stats, previous = SessionStats(day, 0, 0, 0, 0, 0), None
    return ExerciseBlock(
        exercise_id=exercise.id,
        name=exercise.name,
        sets=[SetOut.model_validate(row) for row in rows],
        volume_kg=round(stats.volume_kg, 2),
        top_weight_kg=stats.top_weight_kg,
        e1rm_kg=round(stats.e1rm_kg, 2),
        total_reps=stats.total_reps,
        overload=overload_out(compare_sessions(stats, previous)),
    )


def overload_out(result: OverloadResult) -> Overload:
    values = asdict(result)
    return Overload(**{key: rounded(v) if isinstance(v, float) else v for key, v in values.items()})


def rounded(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)


def _working_sets() -> Select[ExerciseSet, datetime, str]:
    return (
        select(ExerciseSet, Workout.started_at, Workout.name)
        .join(Workout, ExerciseSet.workout_id == Workout.id)
        .where(~ExerciseSet.is_warmup)
        .order_by(Workout.started_at, Workout.id, ExerciseSet.set_index, ExerciseSet.id)
    )


def _sessions_from(
    rows: Sequence[Row[ExerciseSet, datetime, str]], tz: str
) -> list[ExerciseSessionRow]:
    grouped: dict[SessionKey, list[Row[ExerciseSet, datetime, str]]] = defaultdict(list)
    for row in rows:
        grouped[row[0].exercise_id, row[0].workout_id].append(row)
    return [_session(members, tz) for members in grouped.values()]


def _session(members: Sequence[Row[ExerciseSet, datetime, str]], tz: str) -> ExerciseSessionRow:
    first, started_at, workout_name = members[0]
    sets = tuple(_record(member[0]) for member in members)
    stats = session_stats(local_date(started_at, tz), sets)
    if stats is None:
        raise ValueError("Sessions are built from working sets only.")
    return ExerciseSessionRow(
        workout_id=first.workout_id,
        workout_name=workout_name,
        exercise_id=first.exercise_id,
        exercise_name=first.exercise.name,
        started_at=started_at,
        stats=stats,
        sets=sets,
    )


def _record(row: ExerciseSet) -> SetRecord:
    return SetRecord(row.reps, row.weight_kg, row.rpe, row.is_warmup)
