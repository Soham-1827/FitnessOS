"""Readiness, adjustment and takeaways for one day, with the LLM result cached per day."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from hashlib import md5
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app import coach
from app.analytics.adjustment import (
    AdjustmentResult,
    Planned,
    Targets,
    UpcomingEvent,
    decide_adjustment,
)
from app.analytics.readiness import ReadinessInput, ReadinessResult, score_readiness
from app.analytics.series import Series, rolling_average
from app.analytics.strength import compare_sessions, load_ratio, next_target
from app.analytics.trends import SPECS, metric_trend
from app.coach.rules import rule_takeaways
from app.coach.summary import (
    AdjustmentFact,
    BriefingSummary,
    CheckinFact,
    ComponentFact,
    EventFact,
    GoalsFact,
    LiftFact,
    MetricFact,
    PlannedFact,
)
from app.config import AppConfig
from app.enums import Action, Focus, LLMStatus, MetricName
from app.models import BriefingCache, DailyCheckin, UserSettings
from app.schemas.gym import PlannedSession
from app.schemas.insights import (
    Adjustment,
    Briefing,
    MetricTrend,
    Readiness,
    ReadinessComponent,
    SessionPlan,
    Takeaway,
    TargetChange,
)
from app.schemas.planning import EventOut
from app.services.events import events_within
from app.services.gym import get_plan
from app.services.gym_stats import ExerciseSessionRow, working_sessions
from app.services.history import DayView
from app.time import day_bounds, local_date

BASELINE_DAYS = 30
BASELINE_MIN_DAYS = 7
EVENT_WINDOW_H = 48
LIFT_HISTORY_DAYS = 60
RECENT_LIFT_DAYS = 14
MAX_LIFTS = 8
MAX_SESSION_LIFTS = 5
RULES_PROVIDER = "rules"
GYM_FOCUSES = {Focus.PUSH, Focus.PULL, Focus.LEGS, Focus.UPPER, Focus.FULL_BODY}


@dataclass(frozen=True, slots=True)
class DayState:
    """Everything decided for a day before any takeaway is written."""

    view: DayView
    readiness: ReadinessResult
    adjustment: AdjustmentResult
    planned: PlannedSession | None
    upcoming: tuple[EventOut, ...]
    checkin: DailyCheckin | None
    summary: BriefingSummary

    @property
    def input_hash(self) -> str:
        return hash_inputs(self.summary)


def metric_out(
    metric: MetricName, history: Mapping[MetricName, Series], settings: UserSettings, view: DayView
) -> MetricTrend:
    trend = metric_trend(
        metric,
        history.get(metric, {}),
        view.day,
        day_is_over=view.is_over,
        target=target_for(metric, settings),
    )
    return MetricTrend(
        metric=metric,
        unit=trend.unit,
        latest=_round(trend.latest[1]) if trend.latest else None,
        latest_date=trend.latest[0] if trend.latest else None,
        avg_7d=_round(trend.avg_7d.value),
        avg_7d_days=trend.avg_7d.days,
        avg_30d=_round(trend.avg_30d.value),
        avg_30d_days=trend.avg_30d.days,
        delta_7d=_round(trend.delta_7d),
        direction=trend.direction,
        tone=trend.tone,
        target=trend.target,
    )


def target_for(metric: MetricName, settings: UserSettings) -> float | None:
    targets: dict[MetricName, float | None] = {
        MetricName.SLEEP_HOURS: settings.sleep_target_hours,
        MetricName.STEPS: settings.steps_target,
        MetricName.WEIGHT_KG: settings.target_weight_kg,
        MetricName.CALORIES_IN: settings.calorie_target,
        MetricName.PROTEIN_G: settings.protein_target_g,
        MetricName.WATER_ML: settings.water_target_ml,
    }
    return targets.get(metric)


def build_state(
    db: Session,
    settings: UserSettings,
    history: Mapping[MetricName, Series],
    view: DayView,
) -> DayState:
    checkin = db.get(DailyCheckin, view.day)
    planned = next((p for p in get_plan(db) if p.weekday == view.day.weekday()), None)
    upcoming = events_within(db, view.moment, EVENT_WINDOW_H, view.tz)
    lifts = _recent_lifts(db, view)

    volume = dict(history[MetricName.TRAINING_VOLUME])
    ratio = load_ratio(volume, view.day - timedelta(days=1))
    readiness = score_readiness(_readiness_input(history, settings, view, ratio, checkin))
    adjustment = decide_adjustment(
        readiness.band,
        Planned(planned.name, planned.focus, planned.intensity) if planned else None,
        [_engine_event(event, view) for event in upcoming],
        Targets(settings.calorie_target, settings.carbs_target_g, settings.water_target_ml),
    )
    adjustment = _with_lift_targets(adjustment, planned, lifts)
    summary = BriefingSummary(
        date=view.day,
        weekday=f"{view.day:%A}",
        readiness_score=readiness.score,
        readiness_band=readiness.band,
        readiness_components=[
            ComponentFact(label=c.label, score=c.score, detail=c.detail)
            for c in readiness.components
        ],
        metrics=[_metric_fact(metric_out(m, history, settings, view)) for m in MetricName],
        training_load_ratio=_round(ratio),
        lifts=_lift_facts(lifts, view),
        planned=PlannedFact(**planned.model_dump(exclude={"weekday"})) if planned else None,
        adjustment=_adjustment_fact(adjustment),
        events=[_event_fact(event, view.tz) for event in upcoming],
        goals=_goals(settings),
        checkin=_checkin_fact(checkin),
    )
    return DayState(view, readiness, adjustment, planned, tuple(upcoming), checkin, summary)


def _readiness_input(
    history: Mapping[MetricName, Series],
    settings: UserSettings,
    view: DayView,
    ratio: float | None,
    checkin: DailyCheckin | None,
) -> ReadinessInput:
    def baseline(metric: MetricName) -> float | None:
        average = rolling_average(history[metric], view.day - timedelta(days=1), BASELINE_DAYS)
        return average.value if average.days >= BASELINE_MIN_DAYS else None

    return ReadinessInput(
        sleep_hours=history[MetricName.SLEEP_HOURS].get(view.day),
        sleep_target_hours=settings.sleep_target_hours,
        hrv=history[MetricName.HRV].get(view.day),
        hrv_baseline=baseline(MetricName.HRV),
        resting_heart_rate=history[MetricName.RESTING_HEART_RATE].get(view.day),
        rhr_baseline=baseline(MetricName.RESTING_HEART_RATE),
        load_ratio=ratio,
        energy=checkin.energy if checkin else None,
        soreness=checkin.soreness if checkin else None,
    )


def _engine_event(event: EventOut, view: DayView) -> UpcomingEvent:
    return UpcomingEvent(
        title=event.title,
        kind=event.kind,
        hours_until=event.hours_until,
        intensity=event.intensity,
        is_today=local_date(event.starts_at, view.tz) == view.day,
    )


def _recent_lifts(db: Session, view: DayView) -> list[list[ExerciseSessionRow]]:
    """Sessions per exercise before the day itself, so logging a set today changes nothing here."""
    start_of_day, _ = day_bounds(view.day, view.tz)
    since = start_of_day - timedelta(days=LIFT_HISTORY_DAYS)
    history = working_sessions(db, view.tz, since=since, before=start_of_day)
    return sorted(history.values(), key=lambda sessions: sessions[-1].started_at, reverse=True)


def _with_lift_targets(
    adjustment: AdjustmentResult,
    planned: PlannedSession | None,
    lifts: Sequence[Sequence[ExerciseSessionRow]],
) -> AdjustmentResult:
    """Turn "Legs as planned" into weights and reps, from the last time that session was done."""
    session = adjustment.session
    if adjustment.action is not Action.KEEP or session is None or planned is None:
        return adjustment
    if planned.focus not in GYM_FOCUSES or session.steps:
        return adjustment
    same = [s for s in lifts if s[-1].workout_name.casefold() == planned.name.casefold()]
    if not same:
        return adjustment
    last_workout = same[0][-1].workout_id
    steps = tuple(
        _lift_step(sessions[-1]) for sessions in same if sessions[-1].workout_id == last_workout
    )
    return _replace_steps(adjustment, steps[:MAX_SESSION_LIFTS])


def _replace_steps(adjustment: AdjustmentResult, steps: tuple[str, ...]) -> AdjustmentResult:
    if adjustment.session is None:
        return adjustment
    return replace(adjustment, session=replace(adjustment.session, steps=steps))


def _lift_step(last: ExerciseSessionRow) -> str:
    target = next_target(last.sets)
    name = last.exercise_name.capitalize()
    if target is None:
        return name
    load = f" at {target.weight_kg:g} kg" if target.weight_kg else ""
    return f"{name}: {last.stats.working_sets} x {target.reps}{load}"


def _metric_fact(trend: MetricTrend) -> MetricFact:
    gap = (
        None
        if trend.avg_7d is None or trend.target is None
        else round(trend.avg_7d - trend.target, 2)
    )
    values = trend.model_dump(exclude={"latest_date", "avg_30d_days"})
    if SPECS[trend.metric].running_total:
        values["latest"] = None
    return MetricFact(**values, avg_7d_minus_target=gap)


def _lift_facts(lifts: Sequence[Sequence[ExerciseSessionRow]], view: DayView) -> list[LiftFact]:
    oldest = view.day - timedelta(days=RECENT_LIFT_DAYS)
    recent = [sessions for sessions in lifts if sessions[-1].stats.date >= oldest]
    return [_lift_fact(sessions) for sessions in recent[:MAX_LIFTS]]


def _lift_fact(sessions: Sequence[ExerciseSessionRow]) -> LiftFact:
    last = sessions[-1]
    change = compare_sessions(last.stats, sessions[-2].stats if len(sessions) > 1 else None)
    target = next_target(last.sets)
    return LiftFact(
        name=last.exercise_name,
        last_date=last.stats.date,
        status=change.status,
        top_weight_kg=last.stats.top_weight_kg,
        e1rm_kg=round(last.stats.e1rm_kg, 1),
        e1rm_delta_kg=_round(change.e1rm_delta_kg, 1),
        volume_delta_pct=_round(change.volume_delta_pct, 1),
        next_weight_kg=target.weight_kg if target else None,
        next_reps=target.reps if target else None,
    )


def _adjustment_fact(adjustment: AdjustmentResult) -> AdjustmentFact:
    return AdjustmentFact(
        rule=adjustment.rule,
        action=adjustment.action,
        headline=adjustment.headline,
        rationale=adjustment.rationale,
        steps=list(adjustment.session.steps) if adjustment.session else [],
        target_changes=[
            f"{c.label}: {c.base:g} to {c.adjusted:g} {c.unit}" for c in adjustment.changes
        ],
    )


def _event_fact(event: EventOut, tz: str) -> EventFact:
    return EventFact(
        title=event.title,
        kind=event.kind,
        intensity=event.intensity,
        starts_at_local=f"{event.starts_at.astimezone(ZoneInfo(tz)):%A %Y-%m-%d %H:%M}",
        hours_until=round(event.hours_until),
    )


def _goals(settings: UserSettings) -> GoalsFact:
    return GoalsFact(
        calories=settings.calorie_target,
        protein_g=settings.protein_target_g,
        carbs_g=settings.carbs_target_g,
        fat_g=settings.fat_target_g,
        water_ml=settings.water_target_ml,
        steps=settings.steps_target,
        sleep_hours=settings.sleep_target_hours,
        weekly_sessions=settings.weekly_sessions_target,
        weight_kg=settings.target_weight_kg,
    )


def _checkin_fact(checkin: DailyCheckin | None) -> CheckinFact | None:
    if checkin is None:
        return None
    return CheckinFact(
        energy_of_5=checkin.energy,
        soreness_of_5=checkin.soreness,
        adherence_of_5=checkin.adherence,
    )


def hash_inputs(summary: BriefingSummary) -> str:
    """Identity of what the takeaways were written from.

    The countdown to an event and the wording built from it change every minute without being news.
    The rule and action stay in: the same flight can turn "keep" into "swap" as it gets closer.
    """
    wording = {"headline", "rationale", "steps", "target_changes"}
    inputs = summary.model_dump(
        mode="json", exclude={"adjustment": wording, "events": {"__all__": {"hours_until"}}}
    )
    canonical = json.dumps(inputs, sort_keys=True, separators=(",", ":"))
    return md5(canonical.encode(), usedforsecurity=False).hexdigest()


def briefing_for(db: Session, state: DayState, config: AppConfig, now: datetime) -> Briefing:
    """The cached LLM briefing if it still fits, otherwise the rule-based one. Never waits."""
    provider = coach.get_provider(config)
    cached = db.get(BriefingCache, state.view.day)
    if provider is None:
        return _briefing(state, LLMStatus.OFF, now)
    if cached is None:
        # Only today's briefing can be requested, so a past day has nothing pending.
        return _briefing(state, LLMStatus.OFF if state.view.is_over else LLMStatus.PENDING, now)
    same_inputs = cached.input_hash == state.input_hash
    if cached.error is not None:
        return _briefing(state, LLMStatus.FAILED if same_inputs else LLMStatus.PENDING, now)
    if same_inputs and (cached.provider, cached.model) == (provider.name, provider.model):
        return _briefing(state, LLMStatus.FRESH, now, cached)
    return _briefing(state, LLMStatus.STALE, now)


def _briefing(
    state: DayState, status: LLMStatus, now: datetime, cached: BriefingCache | None = None
) -> Briefing:
    takeaways = (
        [Takeaway.model_validate(item) for item in cached.takeaways]
        if cached
        else rule_takeaways(state.summary)
    )
    return Briefing(
        date=state.view.day,
        readiness=Readiness(
            score=state.readiness.score,
            band=state.readiness.band,
            components=[ReadinessComponent.model_validate(c) for c in state.readiness.components],
        ),
        adjustment=adjustment_out(state.adjustment, state.planned),
        takeaways=takeaways,
        provider=cached.provider if cached else RULES_PROVIDER,
        model=cached.model if cached else None,
        llm_status=status,
        generated_at=cached.generated_at if cached else now,
    )


def adjustment_out(result: AdjustmentResult, planned: PlannedSession | None) -> Adjustment:
    session = SessionPlan.model_validate(asdict(result.session)) if result.session else None
    return Adjustment(
        rule=result.rule,
        action=result.action,
        headline=result.headline,
        rationale=result.rationale,
        planned=planned,
        session=session,
        target_changes=[TargetChange.model_validate(change) for change in result.changes],
    )


def _round(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)
