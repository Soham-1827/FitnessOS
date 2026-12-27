"""Where each average ends, and whether a change is good news."""

from datetime import date, timedelta

import pytest

from app.analytics.trends import SPECS, Trend, chart_points, metric_trend, period_end
from app.enums import Direction, MetricName, Tone

TODAY = date(2026, 3, 18)
YESTERDAY = TODAY - timedelta(days=1)

RUNNING_TOTALS = {
    MetricName.STEPS,
    MetricName.ACTIVE_CALORIES,
    MetricName.CALORIES_IN,
    MetricName.PROTEIN_G,
    MetricName.WATER_ML,
    MetricName.TRAINING_VOLUME,
    MetricName.ENERGY_BALANCE,
}


def two_weeks(before: float, now: float, end: date) -> dict[date, float]:
    """`now` on each of the 7 days ending on `end`, `before` on the 7 days before those."""
    values = [now] * 7 + [before] * 7
    return {end - timedelta(days=d): value for d, value in enumerate(values)}


def trend(metric: MetricName, before: float, now: float, target: float | None = None) -> Trend:
    data = two_weeks(before, now, YESTERDAY if metric in RUNNING_TOTALS else TODAY)
    return metric_trend(metric, data, TODAY, day_is_over=False, target=target)


@pytest.mark.parametrize("metric", list(MetricName))
def test_running_totals_end_yesterday_and_the_rest_today(metric: MetricName) -> None:
    expected = YESTERDAY if metric in RUNNING_TOTALS else TODAY
    assert period_end(metric, TODAY, day_is_over=False) == expected
    assert period_end(metric, TODAY, day_is_over=True) == TODAY


def test_every_metric_is_defined_with_a_unit() -> None:
    assert set(SPECS) == set(MetricName)
    assert all(spec.unit for spec in SPECS.values())


@pytest.mark.parametrize(
    ("metric", "before", "now", "target", "direction", "good"),
    [
        (MetricName.SLEEP_HOURS, 6, 8, 8, Direction.UP, True),
        (MetricName.SLEEP_HOURS, 8, 6, 8, Direction.DOWN, False),
        (MetricName.HRV, 50, 65, None, Direction.UP, True),
        (MetricName.HRV, 65, 50, None, Direction.DOWN, False),
        (MetricName.RESTING_HEART_RATE, 60, 50, None, Direction.DOWN, True),
        (MetricName.RESTING_HEART_RATE, 50, 60, None, Direction.UP, False),
        (MetricName.STEPS, 5000, 9000, 9000, Direction.UP, True),
        (MetricName.STEPS, 9000, 5000, 9000, Direction.DOWN, False),
        # Weight and intake have no good direction of their own, only a target to move towards
        (MetricName.WEIGHT_KG, 80, 78, 75, Direction.DOWN, True),
        (MetricName.WEIGHT_KG, 72, 70, 75, Direction.DOWN, False),
        (MetricName.WEIGHT_KG, 70, 72, 75, Direction.UP, True),
        (MetricName.CALORIES_IN, 3000, 2500, 2400, Direction.DOWN, True),
        (MetricName.CALORIES_IN, 2000, 1500, 2400, Direction.DOWN, False),
        (MetricName.PROTEIN_G, 90, 140, 150, Direction.UP, True),
        (MetricName.WATER_ML, 3000, 1500, 3000, Direction.DOWN, False),
    ],
)
def test_tone(
    metric: MetricName,
    before: float,
    now: float,
    target: float | None,
    direction: Direction,
    good: bool,
) -> None:
    result = trend(metric, before, now, target)
    assert result.delta_7d == pytest.approx(now - before)
    assert result.direction is direction
    assert (result.tone is Tone.GOOD) is good
    if not good:
        assert result.tone in {Tone.CAUTION, Tone.ALERT}


@pytest.mark.parametrize(
    ("metric", "before", "now", "target"),
    [
        pytest.param(MetricName.WEIGHT_KG, 80, 78, None, id="weight without a target"),
        pytest.param(MetricName.WEIGHT_KG, 76, 74, 75, id="as far past the target as before it"),
        pytest.param(MetricName.WATER_ML, 5000, 4000, 3000, id="less water but still enough"),
        pytest.param(MetricName.TRAINING_VOLUME, 1000, 5000, None, id="more volume"),
        pytest.param(MetricName.SLEEP_HOURS, 8, 8, 8, id="no change"),
    ],
)
def test_neutral(metric: MetricName, before: float, now: float, target: float | None) -> None:
    assert trend(metric, before, now, target).tone is Tone.NEUTRAL


def test_nothing_recorded() -> None:
    result = metric_trend(MetricName.HRV, {}, TODAY, day_is_over=False, target=None)
    assert (result.latest, result.delta_7d, result.direction) == (None, None, None)
    assert result.tone is Tone.NEUTRAL
    assert (result.avg_7d.days, result.avg_30d.days) == (0, 0)


def test_the_average_line_stops_at_the_last_finished_day() -> None:
    data = two_weeks(10, 10, TODAY)
    steps = chart_points(MetricName.STEPS, data, YESTERDAY, TODAY, day_is_over=False)
    assert [(p.value, p.avg) for p in steps] == [(10, 10), (10, None)]
    done = chart_points(MetricName.STEPS, data, YESTERDAY, TODAY, day_is_over=True)
    assert [(p.value, p.avg) for p in done] == [(10, 10), (10, 10)]
    hrv = chart_points(MetricName.HRV, data, YESTERDAY, TODAY, day_is_over=False)
    assert [(p.value, p.avg) for p in hrv] == [(10, 10), (10, 10)]
