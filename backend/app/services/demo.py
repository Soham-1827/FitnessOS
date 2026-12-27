"""Thirty believable days for a first launch. Every row is tagged source='demo'."""

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from hashlib import md5
from zoneinfo import ZoneInfo

from sqlalchemy import delete, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.enums import EventKind, Focus, HealthMetric, Intensity, Level, Source, WorkoutKind
from app.models import (
    DailyCheckin,
    Event,
    ExerciseSet,
    HealthRecord,
    MealLog,
    PlannedDay,
    WaterLog,
    Workout,
)
from app.schemas.gym import PlannedSession, SetIn
from app.services.demo_profile import (
    BUSY_DAYS_AGO,
    LATER_EVENTS,
    LIFTS,
    MEALS,
    NO_CHECKIN_DAYS_AGO,
    NO_MEALS_DAYS_AGO,
    NO_SLEEP_DAYS_AGO,
    NO_WATCH_DAYS_AGO,
    PAST_EVENTS,
    SKIPPED_RUN_DAYS_AGO,
    SLIPPED_LIFT,
    WATER,
    DemoEvent,
    Lift,
)
from app.services.gym import (
    DEFAULT_PLAN,
    get_plan,
    insert_sets,
    remove_unused_exercises,
    save_plan,
)
from app.services.rollup import rebuild_days
from app.services.settings import get_settings
from app.time import local_date

SEED = 20
WATCH = "Demo Watch"
PROGRESSION_WEEKS = 10
DEMO_MODELS = (HealthRecord, Workout, WaterLog, MealLog, Event, DailyCheckin)


@dataclass(frozen=True, slots=True)
class Body:
    """One day of the simulated person, before it is split into records."""

    day: date
    ago: int
    planned: PlannedSession
    sleep_hours: float
    hrv: float
    resting_heart_rate: float
    steps: int
    active_calories: float
    weight_kg: float
    wake_at: datetime


def seed(db: Session, now: datetime, days: int = 30) -> dict[str, int]:
    """Insert deterministic demo rows tagged source='demo' and return row counts per table.

    Re-running replaces the previous demo data.
    """
    clear(db)
    tz = ZoneInfo(get_settings(db).timezone)
    today = local_date(now, tz.key)
    plan = _demo_plan(db, today)
    rng = random.Random(SEED)  # noqa: S311 - repeatable demo data, nothing secret
    bodies = _simulate(rng, today, days, plan, tz)

    records = [record for body in bodies for record in _watch_records(body, now, tz)]
    db.add_all(records)
    workouts, sets = _add_workouts(db, rng, bodies, now, tz)
    meals = [m for b in bodies for m in _meals(rng, b, now, tz)]
    water = [w for b in bodies for w in _water(rng, b, now, tz)]
    events = _events(now, today, tz, plan[today.weekday()])
    db.add_all([*meals, *water, *events])
    checkins = _add_checkins(db, rng, bodies)
    rebuild_days(db, {record.local_date for record in records}, tz.key)
    return {
        "health_records": len(records),
        "workouts": workouts,
        "exercise_sets": sets,
        "meal_logs": len(meals),
        "water_logs": len(water),
        "events": len(events),
        "daily_checkins": checkins,
    }


def clear(db: Session) -> int:
    """Delete demo rows, then rebuild affected daily_metrics. Returns rows deleted."""
    dates = set(
        db.scalars(
            select(HealthRecord.local_date).where(HealthRecord.source == Source.DEMO).distinct()
        )
    )
    demo_workouts = select(Workout.id).where(Workout.source == Source.DEMO)
    sets = delete(ExerciseSet).where(ExerciseSet.workout_id.in_(demo_workouts))
    removed = len(db.execute(sets.returning(literal(1))).all())
    for model in DEMO_MODELS:
        rows = delete(model).where(model.source == Source.DEMO).returning(literal(1))
        removed += len(db.execute(rows).all())
    db.expire_all()
    remove_unused_exercises(db)
    if dates:
        rebuild_days(db, dates, get_settings(db).timezone)
    if removed:
        _restore_plan(db)
    return removed


# --- Weekly plan ---


def _rotated_plan(shift: int) -> list[PlannedSession]:
    return sorted(
        (day.model_copy(update={"weekday": (day.weekday + shift) % 7}) for day in DEFAULT_PLAN),
        key=lambda day: day.weekday,
    )


def _is_template(plan: Sequence[PlannedSession]) -> bool:
    return any(list(plan) == _rotated_plan(shift) for shift in range(7))


def _demo_plan(db: Session, today: date) -> list[PlannedSession]:
    """Put the heavy leg day on today, unless the user already wrote a plan of their own."""
    current = get_plan(db)
    if not _is_template(current):
        return current
    legs = next(day.weekday for day in DEFAULT_PLAN if day.focus is Focus.LEGS)
    return save_plan(db, _rotated_plan(today.weekday() - legs))


def _restore_plan(db: Session) -> None:
    if _is_template(get_plan(db)):
        db.execute(delete(PlannedDay))
        db.expire_all()


# --- Body ---


def _simulate(
    rng: random.Random, today: date, days: int, plan: Sequence[PlannedSession], tz: ZoneInfo
) -> list[Body]:
    bodies: list[Body] = []
    for ago in reversed(range(days)):
        day = today - timedelta(days=ago)
        previous = bodies[-1] if bodies else None
        bodies.append(_live_one_day(rng, day, ago, plan[day.weekday()], previous, tz))
    return bodies


def _live_one_day(
    rng: random.Random,
    day: date,
    ago: int,
    planned: PlannedSession,
    previous: Body | None,
    tz: ZoneInfo,
) -> Body:
    weekend, busy = day.weekday() >= 5, ago in BUSY_DAYS_AGO
    sleep = rng.gauss(7.9 if weekend else 7.15, 0.35)
    if busy:
        sleep = rng.uniform(5.3, 5.8)
    if ago == 0:
        sleep = 7.4
    sleep = min(9.2, max(5.2, sleep))
    tired = 1.0 if previous and previous.planned.intensity is Intensity.HEAVY else 0.0
    fitness = max(0, 30 - ago) * 0.1
    run = planned.focus is Focus.CARDIO and ago not in SKIPPED_RUN_DAYS_AGO

    steps = rng.gauss(9800 if weekend else 8300, 1100) + (4200 if run else 0)
    if busy:
        steps = rng.gauss(5200, 500)
    trained = planned.focus in LIFTS or run
    wake = datetime.combine(day, time(8, 0) if weekend else time(6, 45), tz)
    return Body(
        day=day,
        ago=ago,
        planned=planned,
        sleep_hours=round(sleep, 2),
        hrv=round(56 + fitness - 5 * max(0.0, 7.4 - sleep) - 3 * tired + rng.gauss(0, 2), 1),
        resting_heart_rate=round(
            56 - fitness * 0.5 + 2 * max(0.0, 7.4 - sleep) + tired + rng.gauss(0, 0.7)
        ),
        steps=max(1800, round(steps)),
        active_calories=round(steps * 0.042 + (260 if trained else 0) + rng.gauss(0, 25)),
        weight_kg=round(78.2 + ago * 0.025 + rng.gauss(0, 0.2), 1),
        wake_at=wake + timedelta(minutes=rng.randint(-15, 20)),
    )


def _watch_records(body: Body, now: datetime, tz: ZoneInfo) -> list[HealthRecord]:
    if body.ago in NO_WATCH_DAYS_AGO:
        return []
    morning = body.wake_at + timedelta(minutes=5)
    records = [
        _record(body, HealthMetric.RESTING_HEART_RATE, body.resting_heart_rate, morning, morning)
    ]
    if body.ago not in NO_SLEEP_DAYS_AGO:
        records += [
            *_sleep_records(body),
            _record(body, HealthMetric.HRV, body.hrv, morning, morning),
        ]
    if body.day.weekday() not in (2, 6):
        records.append(_record(body, HealthMetric.WEIGHT, body.weight_kg, morning, morning))
    records += _movement_records(body, now, tz)
    return [record for record in records if record.end_at <= now]


def _movement_records(body: Body, now: datetime, tz: ZoneInfo) -> list[HealthRecord]:
    """Steps and calories spread evenly over the waking day, so today is only part way there."""
    if now <= body.wake_at:
        return []
    evening = datetime.combine(body.day, time(22), tz)
    end = min(evening, now)
    share = (end - body.wake_at) / (evening - body.wake_at)
    totals = (
        (HealthMetric.STEPS, body.steps),
        (HealthMetric.ACTIVE_CALORIES, body.active_calories),
    )
    return [
        _record(body, metric, round(total * share), body.wake_at, end) for metric, total in totals
    ]


def _sleep_records(body: Body) -> list[HealthRecord]:
    """Two stretches with a short wake-up between them, as a watch would report."""
    first = timedelta(hours=round(body.sleep_hours * 0.55, 2))
    second = timedelta(hours=body.sleep_hours) - first
    woke_at_night = body.wake_at - second
    stretches = ((first, woke_at_night - timedelta(minutes=12)), (second, body.wake_at))
    return [
        _record(body, HealthMetric.SLEEP, round(length / timedelta(hours=1), 3), end - length, end)
        for length, end in stretches
    ]


def _record(
    body: Body, metric: HealthMetric, value: float, start: datetime, end: datetime
) -> HealthRecord:
    identity = f"demo|{metric}|{start.isoformat()}"
    return HealthRecord(
        record_hash=md5(identity.encode(), usedforsecurity=False).hexdigest(),
        metric=metric,
        source_name=WATCH,
        value=value,
        start_at=start,
        end_at=end,
        local_date=body.day,
        source=Source.DEMO,
    )


# --- Training ---


def _add_workouts(
    db: Session, rng: random.Random, bodies: Iterable[Body], now: datetime, tz: ZoneInfo
) -> tuple[int, int]:
    """Today's session is left open: it is the one the app has advice about."""
    past = [body for body in bodies if body.ago > 0]
    latest_push = min((b.ago for b in past if b.planned.focus is Focus.PUSH), default=None)
    added: list[tuple[Workout, list[SetIn]]] = []
    for body in past:
        if body.planned.focus in LIFTS:
            entries = _sets(rng, body, slipped=body.ago == latest_push)
            added.append((_gym_workout(rng, body, tz), entries))
        elif body.planned.focus is Focus.CARDIO and body.ago not in SKIPPED_RUN_DAYS_AGO:
            added.append((_run(rng, body, tz), []))
    done = [(workout, entries) for workout, entries in added if workout.started_at <= now]
    db.add_all([workout for workout, _ in done])
    db.flush()
    return len(done), sum(len(insert_sets(db, workout.id, entries)) for workout, entries in done)


def _starts(body: Body, weekday: time, weekend: time, tz: ZoneInfo) -> datetime:
    return datetime.combine(body.day, weekend if body.day.weekday() >= 5 else weekday, tz)


def _gym_workout(rng: random.Random, body: Body, tz: ZoneInfo) -> Workout:
    minutes = rng.randint(52, 71)
    started = _starts(body, time(18, 30), time(10, 30), tz)
    return Workout(
        kind=WorkoutKind.STRENGTH,
        name=body.planned.name,
        started_at=started + timedelta(minutes=rng.randint(-20, 25)),
        duration_min=minutes,
        calories=round(minutes * 5.6),
        source=Source.DEMO,
    )


def _run(rng: random.Random, body: Body, tz: ZoneInfo) -> Workout:
    long_run = body.planned.intensity is not Intensity.EASY
    distance = round(rng.uniform(9.0, 11.5) if long_run else rng.uniform(4.6, 5.8), 2)
    return Workout(
        kind=WorkoutKind.RUN,
        name=body.planned.name,
        started_at=_starts(body, time(7, 10), time(8, 45), tz),
        duration_min=round(distance * rng.uniform(5.5, 6.1), 1),
        distance_km=distance,
        calories=round(distance * 68),
        source=Source.DEMO,
    )


def _sets(rng: random.Random, body: Body, slipped: bool) -> list[SetIn]:
    lifts = LIFTS[body.planned.focus]
    main = lifts[0]
    warmup = SetIn(
        exercise=main.exercise,
        reps=8,
        weight_kg=round(_weight(main, body.ago) * 0.5 / 2.5) * 2.5,
        is_warmup=True,
    )
    chosen = [
        SLIPPED_LIFT if slipped and lift.exercise == SLIPPED_LIFT.exercise else lift
        for lift in lifts
    ]
    return [warmup, *(entry for lift in chosen for entry in _lift_sets(rng, lift, body.ago))]


def _lift_sets(rng: random.Random, lift: Lift, ago: int) -> list[SetIn]:
    effort = 9.5 if lift is SLIPPED_LIFT else rng.choice((7.0, 7.5, 8.0))
    weight = _weight(lift, ago)
    return [
        SetIn(
            exercise=lift.exercise,
            reps=lift.reps,
            weight_kg=weight,
            rpe=min(max(9.0, effort), effort + 0.5 * index),
        )
        for index in range(lift.sets)
    ]


def _weight(lift: Lift, ago: int) -> float:
    weeks = min(ago // 7, PROGRESSION_WEEKS)
    return max(0.0, lift.current_kg - weeks * lift.weekly_step_kg)


# --- Food, water, check-ins, calendar ---


def _meals(rng: random.Random, body: Body, now: datetime, tz: ZoneInfo) -> list[MealLog]:
    if body.ago in NO_MEALS_DAYS_AGO:
        return []
    chosen = [
        (
            datetime.combine(body.day, at, tz) + timedelta(minutes=rng.randint(-20, 25)),
            rng.choice(dishes),
        )
        for at, dishes in MEALS
    ]
    return [
        MealLog(
            logged_at=logged,
            description=dish.description,
            calories=dish.calories,
            protein_g=dish.protein_g,
            carbs_g=dish.carbs_g,
            fat_g=dish.fat_g,
            source=Source.DEMO,
        )
        for logged, dish in chosen
        if logged <= now
    ]


def _water(rng: random.Random, body: Body, now: datetime, tz: ZoneInfo) -> list[WaterLog]:
    drinks = [
        (
            datetime.combine(body.day, at, tz) + timedelta(minutes=rng.randint(-25, 25)),
            amount,
            rng.random() < 0.10,
        )
        for at, amount in WATER
    ]
    return [
        WaterLog(logged_at=logged, amount_ml=amount, source=Source.DEMO)
        for logged, amount, forgot in drinks
        if logged <= now and not forgot
    ]


def _add_checkins(db: Session, rng: random.Random, bodies: Iterable[Body]) -> int:
    """Not for today: answering it is the first thing to try in the app."""
    answered = [b for b in bodies if b.ago > 0 and b.ago not in NO_CHECKIN_DAYS_AGO]
    rows = [
        {
            "date": body.day,
            "energy": 2 if body.sleep_hours < 6 else rng.choice((3, 4, 4, 5)),
            "soreness": rng.choice((2, 3)) + (body.planned.intensity is Intensity.EASY),
            "adherence": rng.choice((3, 4, 4, 5)),
            "source": Source.DEMO,
        }
        for body in answered
    ]
    if not rows:
        return 0
    added = db.execute(
        insert(DailyCheckin).values(rows).on_conflict_do_nothing().returning(DailyCheckin.date)
    )
    return len(added.all())


def _events(now: datetime, today: date, tz: ZoneInfo, planned: PlannedSession) -> list[Event]:
    calendar = [
        _event(item, datetime.combine(today + timedelta(days=item.day), item.at, tz))
        for item in (*PAST_EVENTS, *LATER_EVENTS)
    ]
    return [_next_event(now, today, tz, planned), *calendar]


def _next_event(now: datetime, today: date, tz: ZoneInfo, planned: PlannedSession) -> Event:
    """Something close enough to change today's plan, at whatever hour this runs."""
    tomorrow = today + timedelta(days=1)
    if planned.intensity is not Intensity.HEAVY:
        race = DemoEvent("Parkrun 5K", EventKind.RACE, 1, time(9), 1, Level.MEDIUM)
        return _event(race, datetime.combine(tomorrow, race.at, tz))
    flight = DemoEvent("Flight to Lisbon", EventKind.FLIGHT, 1, time(7, 15), 3, Level.MEDIUM)
    departure = datetime.combine(tomorrow, flight.at, tz)
    if departure - now > timedelta(hours=23):
        departure = datetime.combine(today, time(21, 30), tz)
    return _event(flight, departure)


def _event(item: DemoEvent, starts_at: datetime) -> Event:
    return Event(
        title=item.title,
        kind=item.kind,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=item.hours),
        intensity=item.intensity,
        notes=item.notes,
        source=Source.DEMO,
    )
