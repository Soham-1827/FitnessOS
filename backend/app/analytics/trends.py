"""How each metric is averaged, when a change counts, and whether the change is good."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from app.analytics.series import (
    Average,
    Point,
    Series,
    latest,
    period_delta,
    rolling_average,
    rolling_points,
)
from app.enums import Direction, MetricName, Tone

# up, down: that direction is good. towards: closer to the target is good. at_least: only a
# shortfall matters. None: a change says nothing on its own.
Aim = Literal["up", "down", "towards", "at_least"]


@dataclass(frozen=True, slots=True)
class MetricSpec:
    unit: str
    flat_below: float  # a smaller 7-day change is reported as flat
    aim: Aim | None = None
    running_total: bool = False  # grows during the day, so today is unfinished
    alert_from: float | None = None  # a bad change this large is an alert, not a caution


SPECS: Mapping[MetricName, MetricSpec] = {
    MetricName.SLEEP_HOURS: MetricSpec("h", 0.15, "up", alert_from=0.75),
    MetricName.HRV: MetricSpec("ms", 1.5, "up", alert_from=8),
    MetricName.RESTING_HEART_RATE: MetricSpec("bpm", 0.7, "down", alert_from=4),
    MetricName.STEPS: MetricSpec("steps", 300, "up", running_total=True),
    MetricName.ACTIVE_CALORIES: MetricSpec("kcal", 25, running_total=True),
    MetricName.WEIGHT_KG: MetricSpec("kg", 0.2, "towards"),
    MetricName.CALORIES_IN: MetricSpec("kcal", 75, "towards", running_total=True),
    MetricName.PROTEIN_G: MetricSpec("g", 5, "at_least", running_total=True),
    MetricName.ENERGY_BALANCE: MetricSpec("kcal", 75, running_total=True),
    MetricName.WATER_ML: MetricSpec("ml", 150, "at_least", running_total=True),
    MetricName.TRAINING_VOLUME: MetricSpec("kg", 100, running_total=True),
}


@dataclass(frozen=True, slots=True)
class Trend:
    metric: MetricName
    unit: str
    latest: tuple[date, float] | None
    avg_7d: Average
    avg_30d: Average
    delta_7d: float | None
    direction: Direction | None
    tone: Tone
    target: float | None


def period_end(metric: MetricName, day: date, day_is_over: bool) -> date:
    unfinished = SPECS[metric].running_total and not day_is_over
    return day - timedelta(days=1) if unfinished else day


def metric_trend(
    metric: MetricName, series: Series, day: date, *, day_is_over: bool, target: float | None
) -> Trend:
    spec = SPECS[metric]
    end = period_end(metric, day, day_is_over)
    average = rolling_average(series, end, 7)
    delta = period_delta(series, end)
    direction = _direction(spec, delta)
    return Trend(
        metric=metric,
        unit=spec.unit,
        latest=latest(series, day),
        avg_7d=average,
        avg_30d=rolling_average(series, end, 30),
        delta_7d=delta,
        direction=direction,
        tone=_tone(spec, direction, delta, average.value, target),
        target=target,
    )


def chart_points(
    metric: MetricName, series: Series, start: date, day: date, *, day_is_over: bool
) -> list[Point]:
    """Daily values, with the average line stopping at the last finished day."""
    end = period_end(metric, day, day_is_over)
    points = rolling_points(series, start, day)
    return [p if p.date <= end else Point(p.date, p.value, None) for p in points]


def _direction(spec: MetricSpec, delta: float | None) -> Direction | None:
    if delta is None:
        return None
    if abs(delta) < spec.flat_below:
        return Direction.FLAT
    return Direction.UP if delta > 0 else Direction.DOWN


def _tone(
    spec: MetricSpec,
    direction: Direction | None,
    delta: float | None,
    average: float | None,
    target: float | None,
) -> Tone:
    if delta is None or average is None or direction in (None, Direction.FLAT):
        return Tone.NEUTRAL
    better = _is_better(spec, delta, average, target)
    if better is None:
        return Tone.NEUTRAL
    if better:
        return Tone.GOOD
    alert = spec.alert_from is not None and abs(delta) >= spec.alert_from
    return Tone.ALERT if alert else Tone.CAUTION


def _is_better(spec: MetricSpec, delta: float, average: float, target: float | None) -> bool | None:
    if spec.aim == "up":
        return delta > 0
    if spec.aim == "down":
        return delta < 0
    if spec.aim is None or target is None:
        return None
    gap, gap_before = target - average, target - (average - delta)
    if spec.aim == "at_least":
        gap, gap_before = max(0.0, gap), max(0.0, gap_before)
    return None if abs(gap) == abs(gap_before) else abs(gap) < abs(gap_before)
