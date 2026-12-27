from datetime import datetime, timedelta
from hashlib import md5
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.enums import Focus, HealthMetric, Source, WorkoutKind
from app.models import ExerciseSet, HealthRecord, MealLog, WaterLog, Workout
from app.parsing.cardio import LABELS
from app.parsing.quick_add import parse
from app.schemas.gym import SetIn
from app.schemas.logs import (
    CardioEntry,
    EntryRef,
    MealEntry,
    ParsedEntry,
    QuickAddOut,
    QuickAddPreview,
    SetsEntry,
    SleepEntry,
    WaterEntry,
    WeightEntry,
)
from app.services.gym import claim_workout, get_plan, insert_sets, remove_unused_exercises
from app.services.rollup import day_total_moment, rebuild_days
from app.services.settings import get_settings
from app.time import day_bounds, local_date

MANUAL_SOURCE_NAME = "manual"
UNPLANNED_SESSION = "Strength"
NOT_LIFTING = {Focus.CARDIO, Focus.MOBILITY, Focus.REST}


def preview(text: str) -> QuickAddPreview:
    return QuickAddPreview(entry=parse(text))


def save(db: Session, text: str, now: datetime) -> QuickAddOut:
    """Sets join today's latest strength workout, or start one named after today's plan."""
    entry = parse(text)
    return QuickAddOut(entry=entry, ref=EntryRef(kind=entry.kind, ids=_store(db, entry, now)))


def _store(db: Session, entry: ParsedEntry, now: datetime) -> list[int]:
    match entry:
        case WaterEntry():
            water = WaterLog(amount_ml=entry.amount_ml, logged_at=now, source=Source.QUICK_ADD)
            return _add(db, water)
        case MealEntry():
            values = entry.model_dump(exclude={"kind", "summary"})
            return _add(db, MealLog(**values, logged_at=now, source=Source.QUICK_ADD))
        case SetsEntry():
            workout_id = _todays_session(db, now)
            sets = [SetIn(exercise=entry.exercise, **s.model_dump()) for s in entry.sets]
            return insert_sets(db, workout_id, sets)
        case WeightEntry():
            return _add_health(db, HealthMetric.WEIGHT, entry.weight_kg, now)
        case SleepEntry():
            return _add_health(db, HealthMetric.SLEEP, entry.hours, now)
        case CardioEntry():
            return _add(db, _cardio_workout(db, entry, now))


def _add(db: Session, row: WaterLog | MealLog | Workout | HealthRecord) -> list[int]:
    db.add(row)
    db.flush()
    return [row.id]


def _add_health(db: Session, metric: HealthMetric, value: float, now: datetime) -> list[int]:
    tz = get_settings(db).timezone
    today = local_date(now, tz)
    moment = day_total_moment(today) if metric is HealthMetric.SLEEP else now
    ids = _add(
        db,
        HealthRecord(
            # Two identical entries are two entries, so there is nothing to derive an identity from.
            record_hash=md5(uuid4().bytes, usedforsecurity=False).hexdigest(),
            metric=metric,
            source_name=MANUAL_SOURCE_NAME,
            value=value,
            start_at=moment,
            end_at=moment,
            local_date=today,
            source=Source.QUICK_ADD,
        ),
    )
    rebuild_days(db, {today}, tz)
    return ids


def _cardio_workout(db: Session, entry: CardioEntry, now: datetime) -> Workout:
    """It just ended, but it still belongs to today if it began before midnight."""
    tz = get_settings(db).timezone
    midnight, _ = day_bounds(local_date(now, tz), tz)
    began = now - timedelta(minutes=entry.duration_min or 0)
    return Workout(
        kind=entry.activity,
        name=LABELS[entry.activity],
        started_at=max(began, midnight),
        duration_min=entry.duration_min,
        distance_km=entry.distance_km,
        source=Source.QUICK_ADD,
    )


def _todays_session(db: Session, now: datetime) -> int:
    tz = get_settings(db).timezone
    today = local_date(now, tz)
    since, until = day_bounds(today, tz)
    latest = db.scalar(
        select(Workout)
        .where(
            Workout.kind == WorkoutKind.STRENGTH,
            Workout.started_at >= since,
            Workout.started_at < until,
        )
        .order_by(Workout.started_at.desc(), Workout.id.desc())
        .limit(1)
    )
    if latest is not None:
        claim_workout(latest)
        return latest.id
    planned = next((day for day in get_plan(db) if day.weekday == today.weekday()), None)
    lifting = planned is not None and planned.focus not in NOT_LIFTING
    name = planned.name if planned and lifting else UNPLANNED_SESSION
    return _add(
        db,
        Workout(kind=WorkoutKind.STRENGTH, name=name, started_at=now, source=Source.QUICK_ADD),
    )[0]


def undo(db: Session, ref: EntryRef) -> int:
    """Delete the rows. Removes a workout left with no sets if quick-add created it."""
    match ref.kind:
        case "water":
            return _delete_own(db, WaterLog, ref.ids)
        case "meal":
            return _delete_own(db, MealLog, ref.ids)
        case "cardio":
            return _delete_own(db, Workout, ref.ids)
        case "sets":
            return _undo_sets(db, ref.ids)
        case "weight" | "sleep":
            return _undo_health(db, ref.ids)


def _delete_own(db: Session, model: type[WaterLog | MealLog | Workout], ids: list[int]) -> int:
    rows = db.scalars(select(model).where(model.id.in_(ids), model.source == Source.QUICK_ADD))
    found = rows.all()
    for row in found:
        db.delete(row)
    db.flush()
    return len(found)


def _undo_sets(db: Session, ids: list[int]) -> int:
    removed = db.execute(
        delete(ExerciseSet).where(ExerciseSet.id.in_(ids)).returning(ExerciseSet.workout_id)
    ).all()
    still_used = select(ExerciseSet.id).where(ExerciseSet.workout_id == Workout.id).exists()
    db.execute(
        delete(Workout).where(
            Workout.id.in_({row.workout_id for row in removed}),
            Workout.source == Source.QUICK_ADD,
            ~still_used,
        ),
        execution_options={"synchronize_session": False},
    )
    remove_unused_exercises(db)
    db.expire_all()
    return len(removed)


def _undo_health(db: Session, ids: list[int]) -> int:
    dates = db.scalars(
        delete(HealthRecord)
        .where(HealthRecord.id.in_(ids), HealthRecord.source == Source.QUICK_ADD)
        .returning(HealthRecord.local_date)
    ).all()
    rebuild_days(db, dates, get_settings(db).timezone)
    return len(dates)
