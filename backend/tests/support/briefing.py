"""Builds the summary JSON the coach works from: an uneventful week, unless told otherwise."""

from datetime import date
from typing import Any

from app.coach.summary import (
    AdjustmentFact,
    BriefingSummary,
    GoalsFact,
    LiftFact,
    MetricFact,
)
from app.enums import Action, Direction, MetricName, OverloadStatus, Tone

GOALS = GoalsFact(
    calories=2400,
    protein_g=150,
    carbs_g=250,
    fat_g=80,
    water_ml=3000,
    steps=9000,
    sleep_hours=8,
    weekly_sessions=4,
    weight_kg=75,
)
PLAN = AdjustmentFact(
    rule="keep", action=Action.KEEP, headline="Go", rationale="Fine", steps=[], target_changes=[]
)


def fact(
    metric: MetricName,
    average: float,
    target: float | None = None,
    delta: float | None = None,
    tone: Tone = Tone.NEUTRAL,
    days: int = 7,
) -> MetricFact:
    return MetricFact(
        metric=metric,
        unit="",
        latest=None,
        avg_7d=average,
        avg_7d_days=days,
        avg_30d=None,
        delta_7d=delta,
        direction=None if delta is None else Direction.UP if delta > 0 else Direction.DOWN,
        tone=tone,
        target=target,
        avg_7d_minus_target=None if target is None else round(average - target, 2),
    )


def lift(name: str, status: OverloadStatus, delta: float) -> LiftFact:
    return LiftFact(
        name=name,
        last_date=date(2026, 3, 16),
        status=status,
        top_weight_kg=80,
        e1rm_kg=106.7,
        e1rm_delta_kg=delta,
        volume_delta_pct=None,
        next_weight_kg=82.5,
        next_reps=10,
    )


NORMAL = (
    fact(MetricName.SLEEP_HOURS, 7.9, 8),
    fact(MetricName.HRV, 60),
    fact(MetricName.CALORIES_IN, 2400, 2400),
    fact(MetricName.PROTEIN_G, 150, 150),
    fact(MetricName.STEPS, 9000, 9000),
)


def summary(*changed: MetricFact, **fields: Any) -> BriefingSummary:
    """An uneventful week, with some facts replaced."""
    facts = {f.metric: f for f in (*NORMAL, *changed)}
    values: dict[str, Any] = {
        "date": date(2026, 3, 18),
        "weekday": "Wednesday",
        "readiness_score": 75,
        "readiness_band": "ready",
        "readiness_components": [],
        "metrics": list(facts.values()),
        "training_load_ratio": 1.0,
        "lifts": [lift("bench press", OverloadStatus.HELD, 0)],
        "planned": None,
        "adjustment": PLAN,
        "events": [],
        "goals": GOALS,
        "checkin": None,
    }
    return BriefingSummary(**{**values, **fields})
