from collections.abc import Mapping
from datetime import date, datetime, timedelta

from sqlalchemy import literal, select, text, union_all
from sqlalchemy.orm import Session, selectinload

import app.coach as coach
from app.analytics.adjustment import AdjustmentResult
from app.analytics.series import Series
from app.analytics.streaks import streak
from app.analytics.trends import chart_points
from app.coach import CoachProvider
from app.coach.generate import write_takeaways
from app.coach.reply import CoachError
from app.config import AppConfig
from app.enums import LLMStatus, MetricName, Source
from app.errors import AppError
from app.models import (
    BriefingCache,
    DailyCheckin,
    Event,
    HealthRecord,
    MealLog,
    UserSettings,
    WaterLog,
    Workout,
)
from app.schemas.gym import WorkoutOut
from app.schemas.insights import (
    Briefing,
    MetricSeries,
    NutritionToday,
    Progress,
    Streak,
    Takeaway,
    TodayOut,
    TrendPoint,
    TrendsOut,
    WaterToday,
)
from app.schemas.logs import CheckinOut, MealOut, WaterOut
from app.services.briefing import DayState, briefing_for, build_state, metric_out, target_for
from app.services.gym_stats import rounded, workouts_out
from app.services.history import DayView, load_history
from app.services.settings import get_settings
from app.time import day_bounds, local_date

TODAY_METRICS = (
    MetricName.SLEEP_HOURS,
    MetricName.HRV,
    MetricName.RESTING_HEART_RATE,
    MetricName.STEPS,
    MetricName.ACTIVE_CALORIES,
    MetricName.WEIGHT_KG,
)
STREAKS = (
    (MetricName.STEPS, "Steps"),
    (MetricName.SLEEP_HOURS, "Sleep"),
    (MetricName.PROTEIN_G, "Protein"),
    (MetricName.WATER_ML, "Water"),
)
ONE_REFRESH_PER_DAY = text("SELECT pg_advisory_xact_lock(7203416, :day)")
DEMO_TABLES = (HealthRecord, Workout, WaterLog, MealLog, Event, DailyCheckin)


def today(db: Session, now: datetime, config: AppConfig, day: date | None = None) -> TodayOut:
    """Never calls an LLM. See 'Briefing lifecycle' in the design doc."""
    settings = get_settings(db)
    view = _view(settings, now, day)
    history = load_history(db, settings, view)
    state = build_state(db, settings, history, view)
    since, until = day_bounds(view.day, view.tz)
    steps = history[MetricName.STEPS].get(view.day)
    return TodayOut(
        date=view.day,
        timezone=view.tz,
        briefing=briefing_for(db, state, config, now),
        metrics=[metric_out(metric, history, settings, view) for metric in TODAY_METRICS],
        nutrition=_nutrition(db, settings, state.adjustment, since, until),
        water=_water(db, settings, state.adjustment, since, until),
        steps=None if steps is None else progress(steps, settings.steps_target),
        planned=state.planned,
        workouts=_workouts(db, since, until, view.tz),
        checkin=CheckinOut.model_validate(state.checkin) if state.checkin else None,
        upcoming=list(state.upcoming),
        streaks=_streaks(history, settings, view),
        has_demo_data=_has_demo_data(db),
    )


def refresh_briefing(db: Session, now: datetime, config: AppConfig) -> Briefing:
    """The only place that calls an LLM. Any failure leaves the rule-based takeaways in place."""
    settings = get_settings(db)
    view = _view(settings, now, None)
    # Two open tabs must not pay for the same briefing twice. The second finds the first's answer.
    db.execute(ONE_REFRESH_PER_DAY, {"day": view.day.toordinal()})
    state = build_state(db, settings, load_history(db, settings, view), view)
    current = briefing_for(db, state, config, now)
    provider = coach.get_provider(config)
    if provider is None or current.llm_status is LLMStatus.FRESH:
        return current
    takeaways, failure = _ask(provider, state)
    db.merge(
        BriefingCache(
            date=view.day,
            input_hash=state.input_hash,
            summary=state.summary.model_dump(mode="json"),
            takeaways=[takeaway.model_dump(mode="json") for takeaway in takeaways],
            provider=provider.name,
            model=provider.model,
            error=failure,
            generated_at=now,
        )
    )
    db.flush()
    return briefing_for(db, state, config, now)


def _ask(provider: CoachProvider, state: DayState) -> tuple[list[Takeaway], str | None]:
    try:
        return write_takeaways(provider, state.summary), None
    except CoachError as error:
        return [], str(error)


def trends(db: Session, now: datetime, days: int) -> TrendsOut:
    settings = get_settings(db)
    view = _view(settings, now, None)
    history = load_history(db, settings, view)
    start = view.day - timedelta(days=days - 1)
    return TrendsOut(
        start=start,
        end=view.day,
        series=[_series(metric, history, settings, view, start) for metric in MetricName],
        streaks=_streaks(history, settings, view),
    )


def _view(settings: UserSettings, now: datetime, day: date | None) -> DayView:
    """A past day is judged from its own morning, once all its numbers are in."""
    current = local_date(now, settings.timezone)
    if day is None or day == current:
        return DayView(current, now, is_over=False, tz=settings.timezone)
    if day > current:
        raise AppError("future_day", "That day has not happened yet.", 422)
    start, _ = day_bounds(day, settings.timezone)
    return DayView(day, start, is_over=True, tz=settings.timezone)


def _series(
    metric: MetricName,
    history: Mapping[MetricName, Series],
    settings: UserSettings,
    view: DayView,
    start: date,
) -> MetricSeries:
    points = chart_points(metric, history[metric], start, view.day, day_is_over=view.is_over)
    return MetricSeries(
        **metric_out(metric, history, settings, view).model_dump(),
        points=[
            TrendPoint(date=p.date, value=rounded(p.value), avg_7d=rounded(p.avg)) for p in points
        ],
    )


def _streaks(
    history: Mapping[MetricName, Series], settings: UserSettings, view: DayView
) -> list[Streak]:
    results = []
    for metric, label in STREAKS:
        goal, series = target_for(metric, settings), history[metric]
        if not goal:
            continue
        # Last night's sleep is final by morning, so a short night today does end the streak.
        final = view.is_over or (metric is MetricName.SLEEP_HOURS and view.day in series)
        as_of = view.day + timedelta(days=1) if final else view.day
        found = streak(series, lambda value, goal=goal: value >= goal, as_of)  # type: ignore[misc]
        results.append(
            Streak(key=metric.value, label=label, current=found.current, best=found.best)
        )
    return results


def _nutrition(
    db: Session,
    settings: UserSettings,
    adjustment: AdjustmentResult,
    since: datetime,
    until: datetime,
) -> NutritionToday:
    meals = db.scalars(
        select(MealLog)
        .where(MealLog.logged_at >= since, MealLog.logged_at < until)
        .order_by(MealLog.logged_at, MealLog.id)
    ).all()
    adjusted = {change.key: change.adjusted for change in adjustment.changes}
    carbs, calories = settings.carbs_target_g, settings.calorie_target
    return NutritionToday(
        calories=progress(sum(m.calories for m in meals), calories, adjusted.get("calories")),
        protein_g=progress(sum(m.protein_g or 0 for m in meals), settings.protein_target_g),
        carbs_g=progress(sum(m.carbs_g or 0 for m in meals), carbs, adjusted.get("carbs_g")),
        fat_g=progress(sum(m.fat_g or 0 for m in meals), settings.fat_target_g),
        meals=[MealOut.model_validate(meal) for meal in meals],
    )


def _water(
    db: Session,
    settings: UserSettings,
    adjustment: AdjustmentResult,
    since: datetime,
    until: datetime,
) -> WaterToday:
    logs = db.scalars(
        select(WaterLog)
        .where(WaterLog.logged_at >= since, WaterLog.logged_at < until)
        .order_by(WaterLog.logged_at, WaterLog.id)
    ).all()
    adjusted = {change.key: change.adjusted for change in adjustment.changes}
    total = sum(log.amount_ml for log in logs)
    return WaterToday(
        progress=progress(total, settings.water_target_ml, adjusted.get("water_ml")),
        logs=[WaterOut.model_validate(log) for log in logs],
    )


def progress(value: float, base_target: float, adjusted: float | None = None) -> Progress:
    target = base_target if adjusted is None else adjusted
    return Progress(
        value=round(value, 1),
        target=target,
        base_target=base_target,
        remaining=round(max(0.0, target - value), 1),
        pct=round(value / target * 100, 1) if target > 0 else 100.0,
    )


def _workouts(db: Session, since: datetime, until: datetime, tz: str) -> list[WorkoutOut]:
    rows = db.scalars(
        select(Workout)
        .options(selectinload(Workout.sets))
        .where(Workout.started_at >= since, Workout.started_at < until)
        .order_by(Workout.started_at, Workout.id)
    ).all()
    return workouts_out(db, rows, tz)


def _has_demo_data(db: Session) -> bool:
    found = union_all(
        *(select(literal(1)).where(table.source == Source.DEMO).limit(1) for table in DEMO_TABLES)
    ).subquery()
    return db.scalar(select(literal(1)).select_from(found).limit(1)) is not None
