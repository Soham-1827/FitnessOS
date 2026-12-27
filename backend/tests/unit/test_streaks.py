from datetime import date, timedelta

import pytest

from app.analytics.streaks import StreakResult, streak

TODAY = date(2026, 3, 18)
TARGET = 100


def run(values: dict[int, float]) -> StreakResult:
    """Keys are days before today. A day counts when its value reaches 100."""
    data = {TODAY - timedelta(days=d): v for d, v in values.items()}
    return streak(data, lambda value: value >= TARGET, TODAY)


@pytest.mark.parametrize(
    ("values", "current", "best"),
    [
        pytest.param({}, 0, 0, id="no data"),
        pytest.param({0: 100}, 1, 1, id="today only, exactly on target"),
        pytest.param({0: 99}, 0, 0, id="today only, not there yet"),
        pytest.param({0: 100, 1: 100, 2: 100}, 3, 3, id="today met extends the run"),
        pytest.param({0: 40, 1: 100, 2: 100}, 2, 2, id="unfinished today does not break it"),
        pytest.param({1: 100, 2: 100}, 2, 2, id="nothing recorded today does not break it"),
        pytest.param({0: 100, 1: 20, 2: 100}, 1, 1, id="a missed yesterday breaks it"),
        pytest.param({0: 100, 2: 100, 3: 100}, 1, 2, id="a missing yesterday breaks it"),
        pytest.param({2: 100, 3: 100}, 0, 2, id="last met two days ago"),
        pytest.param({0: 50, 1: 50, 2: 100}, 0, 1, id="missed yesterday and today unfinished"),
        pytest.param(
            {0: 100, 1: 100, 5: 100, 6: 100, 7: 100, 8: 100}, 2, 4, id="best is an older run"
        ),
        pytest.param({0: 100, 1: 100, 2: 100, 5: 100}, 3, 3, id="best is the current run"),
        pytest.param({-1: 100, -2: 100, 0: 100}, 1, 1, id="future days are ignored"),
        pytest.param({-1: 100, -2: 100, -3: 100}, 0, 0, id="only future days"),
        pytest.param({0: 40, -1: 100, 1: 100}, 1, 1, id="future does not bridge an unmet today"),
    ],
)
def test_streak(values: dict[int, float], current: int, best: int) -> None:
    assert run(values) == StreakResult(current=current, best=best)


def test_runs_across_a_year_end() -> None:
    days = [date(2025, 12, 30), date(2025, 12, 31), date(2026, 1, 1), date(2026, 1, 2)]
    result = streak(dict.fromkeys(days, 1.0), bool, date(2026, 1, 2))
    assert result == StreakResult(current=4, best=4)


def test_met_decides_what_counts() -> None:
    # For a ceiling, such as staying under a calorie target, low is good
    data = {TODAY - timedelta(days=d): v for d, v in {0: 90, 1: 80, 2: 120}.items()}
    assert streak(data, lambda v: v <= 100, TODAY) == StreakResult(current=2, best=2)
