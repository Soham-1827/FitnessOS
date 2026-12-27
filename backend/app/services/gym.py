from collections.abc import Iterable, Sequence
from dataclasses import asdict
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.analytics.strength import compare_sessions, load_ratio, next_target
from app.enums import Focus, Intensity, Source
from app.errors import AppError
from app.models import Exercise, ExerciseSet, PlannedDay, Workout
from app.parsing.exercises import muscle_group, normalise_exercise
from app.schemas.gym import (
    ExerciseProgress,
    ExerciseSession,
    ExerciseSummary,
    GymSummary,
    NextTarget,
    PlannedSession,
    SetIn,
    WeekVolume,
    WorkoutIn,
    WorkoutOut,
)
from app.services.gym_stats import (
    ExerciseSessionRow,
    rounded,
    strength_days,
    working_sessions,
    workouts_out,
)
from app.services.lookup import get_or_404
from app.services.settings import get_settings
from app.time import day_bounds, local_date

SUMMARY_WEEKS = 8

DEFAULT_PLAN = (
    PlannedSession(weekday=0, name="Push", focus=Focus.PUSH, intensity=Intensity.HEAVY),
    PlannedSession(weekday=1, name="Easy run", focus=Focus.CARDIO, intensity=Intensity.EASY),
    PlannedSession(weekday=2, name="Pull", focus=Focus.PULL, intensity=Intensity.MODERATE),
    PlannedSession(weekday=3, name="Legs", focus=Focus.LEGS, intensity=Intensity.HEAVY),
    PlannedSession(weekday=4, name="Rest", focus=Focus.REST, intensity=Intensity.REST),
    PlannedSession(weekday=5, name="Upper", focus=Focus.UPPER, intensity=Intensity.MODERATE),
    PlannedSession(weekday=6, name="Long run", focus=Focus.CARDIO, intensity=Intensity.MODERATE),
)


def summary(db: Session, now: datetime) -> GymSummary:
    """Last 8 ISO weeks, oldest first, empty weeks included."""
    settings = get_settings(db)
    today = local_date(now, settings.timezone)
    this_week = today - timedelta(days=today.weekday())
    first_week = this_week - timedelta(weeks=SUMMARY_WEEKS - 1)
    since, _ = day_bounds(first_week, settings.timezone)
    sessions = [s for s in strength_days(db, since, settings.timezone) if s[0] <= today]

    weeks = []
    for start in (first_week + timedelta(weeks=n) for n in range(SUMMARY_WEEKS)):
        volumes = [volume for day, volume in sessions if start <= day < start + timedelta(weeks=1)]
        weeks.append(
            WeekVolume(week_start=start, volume_kg=round(sum(volumes), 2), sessions=len(volumes))
        )
    daily = {day: 0.0 for day, _ in sessions}
    for day, volume in sessions:
        daily[day] += volume
    return GymSummary(
        sessions_this_week=weeks[-1].sessions,
        sessions_target=settings.weekly_sessions_target,
        volume_this_week_kg=weeks[-1].volume_kg,
        volume_last_week_kg=weeks[-2].volume_kg,
        load_ratio=rounded(load_ratio(daily, today - timedelta(days=1))),
        weeks=weeks,
    )


def list_workouts(db: Session, limit: int, offset: int) -> tuple[list[WorkoutOut], int]:
    """Newest first."""
    total = db.scalar(select(func.count()).select_from(Workout)) or 0
    rows = db.scalars(
        select(Workout)
        .options(selectinload(Workout.sets))
        .order_by(Workout.started_at.desc(), Workout.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return workouts_out(db, rows, get_settings(db).timezone), total


def get_workout(db: Session, workout_id: int) -> WorkoutOut:
    return workouts_out(db, [_get(db, workout_id)], get_settings(db).timezone)[0]


def create_workout(
    db: Session, body: WorkoutIn, now: datetime, source: Source = Source.MANUAL
) -> WorkoutOut:
    values = body.model_dump(exclude={"sets", "started_at"})
    workout = Workout(**values, started_at=body.started_at or now, source=source)
    db.add(workout)
    db.flush()
    insert_sets(db, workout.id, body.sets)
    return get_workout(db, workout.id)


def add_sets(db: Session, workout_id: int, sets: Sequence[SetIn]) -> WorkoutOut:
    workout = _get(db, workout_id)
    claim_workout(workout)
    insert_sets(db, workout.id, sets)
    return get_workout(db, workout_id)


def claim_workout(workout: Workout) -> None:
    """A demo session holding the user's own sets is theirs, so clearing demo data must keep it."""
    if workout.source is Source.DEMO:
        workout.source = Source.MANUAL


def insert_sets(db: Session, workout_id: int, sets: Sequence[SetIn]) -> list[int]:
    """Append sets after the ones already there. Returns the new ids."""
    if not sets:
        return []
    exercises = exercise_ids(db, {s.exercise for s in sets})
    last = db.scalar(
        select(func.max(ExerciseSet.set_index)).where(ExerciseSet.workout_id == workout_id)
    )
    rows = [
        ExerciseSet(
            workout_id=workout_id,
            exercise_id=exercises[s.exercise],
            set_index=index,
            **s.model_dump(exclude={"exercise"}),
        )
        for index, s in enumerate(sets, start=(last or 0) + 1)
    ]
    db.add_all(rows)
    db.flush()
    return [row.id for row in rows]


def exercise_ids(db: Session, names: Iterable[str]) -> dict[str, int]:
    """Ids by the name as given, creating exercises that do not exist yet."""
    normalised = {name: normalise_exercise(name) for name in names}
    if not all(normalised.values()):
        raise AppError("invalid_exercise", "An exercise name needs at least one letter.", 422)
    wanted = sorted(set(normalised.values()))
    db.execute(
        insert(Exercise)
        .values([{"name": name, "muscle_group": muscle_group(name)} for name in wanted])
        .on_conflict_do_nothing(index_elements=[Exercise.name])
    )
    found = db.execute(select(Exercise.name, Exercise.id).where(Exercise.name.in_(wanted)))
    ids = {row.name: row.id for row in found}
    return {name: ids[stored] for name, stored in normalised.items()}


def delete_workout(db: Session, workout_id: int) -> None:
    db.delete(_get(db, workout_id))
    remove_unused_exercises(db)


def delete_set(db: Session, set_id: int) -> None:
    db.delete(get_or_404(db, ExerciseSet, set_id, "Set"))
    remove_unused_exercises(db)


def remove_unused_exercises(db: Session) -> None:
    """A misspelt exercise should not outlive the last set that used it."""
    db.flush()
    used = select(ExerciseSet.id).where(ExerciseSet.exercise_id == Exercise.id).exists()
    db.execute(delete(Exercise).where(~used).execution_options(synchronize_session="fetch"))


def list_exercises(db: Session) -> list[ExerciseSummary]:
    """Most recently trained first."""
    history = working_sessions(db, get_settings(db).timezone)
    exercises = db.scalars(select(Exercise).order_by(Exercise.name)).all()
    trained = sorted(
        (e for e in exercises if e.id in history),
        key=lambda e: history[e.id][-1].started_at,
        reverse=True,
    )
    untrained = [e for e in exercises if e.id not in history]
    return [exercise_summary(e, history.get(e.id, [])) for e in (*trained, *untrained)]


def exercise_progress(db: Session, exercise_id: int) -> ExerciseProgress:
    """Sessions oldest first."""
    exercise = get_or_404(db, Exercise, exercise_id, "Exercise")
    history = working_sessions(db, get_settings(db).timezone, [exercise_id])
    sessions = history.get(exercise_id, [])
    return ExerciseProgress(
        exercise=exercise_summary(exercise, sessions),
        sessions=[_session_out(session) for session in sessions],
    )


def exercise_summary(exercise: Exercise, sessions: Sequence[ExerciseSessionRow]) -> ExerciseSummary:
    if not sessions:
        return ExerciseSummary(
            id=exercise.id,
            name=exercise.name,
            muscle_group=exercise.muscle_group,
            sessions=0,
            last_date=None,
            last_top_weight_kg=None,
            best_e1rm_kg=None,
            status=None,
            next_target=None,
        )
    last = sessions[-1]
    previous = sessions[-2].stats if len(sessions) > 1 else None
    target = next_target(last.sets)
    return ExerciseSummary(
        id=exercise.id,
        name=exercise.name,
        muscle_group=exercise.muscle_group,
        sessions=len(sessions),
        last_date=last.stats.date,
        last_top_weight_kg=last.stats.top_weight_kg,
        best_e1rm_kg=round(max(s.stats.e1rm_kg for s in sessions), 2),
        status=compare_sessions(last.stats, previous).status,
        next_target=NextTarget(**asdict(target)) if target else None,
    )


def _session_out(session: ExerciseSessionRow) -> ExerciseSession:
    values = asdict(session.stats)
    return ExerciseSession(
        workout_id=session.workout_id,
        **{key: round(v, 2) if isinstance(v, float) else v for key, v in values.items()},
    )


def get_plan(db: Session) -> list[PlannedSession]:
    """Seven days, Monday first. Seeds a default template on first use."""
    plan = _stored_plan(db)
    if plan:
        return plan
    db.execute(
        insert(PlannedDay)
        .values([day.model_dump() for day in DEFAULT_PLAN])
        .on_conflict_do_nothing()
    )
    return _stored_plan(db)


def save_plan(db: Session, plan: Sequence[PlannedSession]) -> list[PlannedSession]:
    if sorted(day.weekday for day in plan) != list(range(7)):
        raise AppError(
            "invalid_plan", "The plan needs exactly one entry for each day of the week.", 422
        )
    query = insert(PlannedDay).values([day.model_dump() for day in plan])
    fields = {name: query.excluded[name] for name in ("name", "focus", "intensity")}
    db.execute(query.on_conflict_do_update(index_elements=[PlannedDay.weekday], set_=fields))
    db.expire_all()
    return _stored_plan(db)


def _stored_plan(db: Session) -> list[PlannedSession]:
    rows = db.scalars(select(PlannedDay).order_by(PlannedDay.weekday))
    return [PlannedSession.model_validate(row) for row in rows]


def _get(db: Session, workout_id: int) -> Workout:
    return get_or_404(db, Workout, workout_id, "Workout", selectinload(Workout.sets))
