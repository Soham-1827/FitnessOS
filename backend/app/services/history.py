"""Daily series for the analytics engine, loaded with one grouped query per table."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import ColumnElement, Date, cast, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.analytics.energy import energy_balance
from app.analytics.series import Series
from app.enums import MetricName
from app.models import DailyMetrics, ExerciseSet, MealLog, UserSettings, WaterLog, Workout
from app.time import day_bounds

# Covers a year of charts plus the 30 days before it that their averages need.
HISTORY_DAYS = 400

WATCH_COLUMNS: Mapping[MetricName, str] = {
    MetricName.SLEEP_HOURS: "sleep_hours",
    MetricName.HRV: "hrv",
    MetricName.RESTING_HEART_RATE: "resting_heart_rate",
    MetricName.STEPS: "steps",
    MetricName.ACTIVE_CALORIES: "active_calories",
    MetricName.WEIGHT_KG: "weight_kg",
}


@dataclass(frozen=True, slots=True)
class DayView:
    """The day being looked at and the moment it is looked at from."""

    day: date
    moment: datetime
    is_over: bool
    tz: str


def load_history(db: Session, settings: UserSettings, view: DayView) -> dict[MetricName, Series]:
    first = view.day - timedelta(days=HISTORY_DAYS)
    since, _ = day_bounds(first, view.tz)
    _, until = day_bounds(view.day, view.tz)

    watch = db.scalars(select(DailyMetrics).where(DailyMetrics.date.between(first, view.day))).all()
    series: dict[MetricName, Series] = {
        name: {
            row.date: float(value) for row in watch if (value := getattr(row, column)) is not None
        }
        for name, column in WATCH_COLUMNS.items()
    }
    meal_day = _local_day(MealLog.logged_at, view.tz)
    meals = db.execute(
        select(meal_day, func.sum(MealLog.calories), func.sum(MealLog.protein_g))
        .where(MealLog.logged_at >= since, MealLog.logged_at < until)
        .group_by(meal_day)
    ).all()
    water_day = _local_day(WaterLog.logged_at, view.tz)
    water = db.execute(
        select(water_day, func.sum(WaterLog.amount_ml))
        .where(WaterLog.logged_at >= since, WaterLog.logged_at < until)
        .group_by(water_day)
    ).all()
    series[MetricName.CALORIES_IN] = {day: float(calories) for day, calories, _ in meals}
    series[MetricName.PROTEIN_G] = {day: float(p) for day, _, p in meals if p is not None}
    series[MetricName.WATER_ML] = {day: float(amount) for day, amount in water}
    series[MetricName.TRAINING_VOLUME] = _volume(db, since, until, view.tz)
    series[MetricName.ENERGY_BALANCE] = _finished_balance(series, settings, view)
    return series


def _finished_balance(
    series: Mapping[MetricName, Series], settings: UserSettings, view: DayView
) -> Series:
    """Resting calories cover a whole day, so before midnight today would look like a crash diet."""
    balance = energy_balance(
        series[MetricName.CALORIES_IN],
        series[MetricName.ACTIVE_CALORIES],
        settings.resting_calories,
    )
    return {day: value for day, value in balance.items() if view.is_over or day < view.day}


def _volume(db: Session, since: datetime, until: datetime, tz: str) -> dict[date, float]:
    day = _local_day(Workout.started_at, tz)
    rows = db.execute(
        select(day, func.sum(ExerciseSet.reps * ExerciseSet.weight_kg))
        .join(ExerciseSet, ExerciseSet.workout_id == Workout.id)
        .where(~ExerciseSet.is_warmup, Workout.started_at >= since, Workout.started_at < until)
        .group_by(day)
    ).all()
    return {recorded: float(volume) for recorded, volume in rows}


def _local_day(column: InstrumentedAttribute[datetime], tz: str) -> ColumnElement[date]:
    return cast(func.timezone(tz, column), Date)
