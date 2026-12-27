from datetime import date, timedelta

import pytest

from app.analytics.series import (
    Average,
    latest,
    period_delta,
    rolling_average,
    rolling_points,
)

END = date(2026, 3, 18)


def ago(days: int) -> date:
    return END - timedelta(days=days)


def series(values: dict[int, float]) -> dict[date, float]:
    """Keys are days before END, so {0: 5.0} is a value on END itself."""
    return {ago(days): value for days, value in values.items()}


class TestRollingAverage:
    def test_full_window(self) -> None:
        # (1+2+3+4+5+6+7) / 7 = 4
        data = series({6: 1, 5: 2, 4: 3, 3: 4, 2: 5, 1: 6, 0: 7})
        assert rolling_average(data, END, 7) == Average(4.0, 7)

    def test_missing_days_are_not_zero(self) -> None:
        # (6 + 9) / 2 = 7.5, not 15 / 7
        assert rolling_average(series({5: 6, 1: 9}), END, 7) == Average(7.5, 2)

    def test_a_recorded_zero_does_count(self) -> None:
        # (0 + 10) / 2 = 5
        assert rolling_average(series({2: 0, 1: 10}), END, 7) == Average(5.0, 2)

    def test_first_day_of_window_is_in_and_the_day_before_is_out(self) -> None:
        # 6 days ago is the 7th day of the window; 7 days ago is outside it
        assert rolling_average(series({6: 10}), END, 7) == Average(10.0, 1)
        assert rolling_average(series({7: 10}), END, 7) == Average(None, 0)

    def test_days_after_the_end_are_ignored(self) -> None:
        assert rolling_average(series({-1: 100, 0: 10}), END, 7) == Average(10.0, 1)

    def test_empty_series(self) -> None:
        assert rolling_average({}, END, 7) == Average(None, 0)

    def test_window_of_30(self) -> None:
        # 29 days ago is the 30th day; 30 days ago is out. (10 + 20) / 2 = 15
        data = series({30: 1000, 29: 10, 0: 20})
        assert rolling_average(data, END, 30) == Average(15.0, 2)

    def test_window_crosses_a_leap_day(self) -> None:
        data = {date(2028, 2, 28): 1.0, date(2028, 2, 29): 2.0, date(2028, 3, 1): 6.0}
        # (1 + 2 + 6) / 3 = 3
        assert rolling_average(data, date(2028, 3, 1), 3) == Average(3.0, 3)


class TestPeriodDelta:
    def test_difference_of_the_two_averages(self) -> None:
        # this week 10, last week 8 -> +2
        data = series({**dict.fromkeys(range(7), 10), **dict.fromkeys(range(7, 14), 8)})
        assert period_delta(data, END) == pytest.approx(2.0)

    def test_is_negative_when_falling(self) -> None:
        data = series({0: 50, 1: 50, 2: 50, 7: 60, 8: 60, 9: 60})
        assert period_delta(data, END) == pytest.approx(-10.0)

    def test_averages_use_recorded_days_only(self) -> None:
        # this: (6+7+8)/3 = 7. previous: (5+5+5+9)/4 = 6. delta 1
        data = series({0: 6, 3: 7, 6: 8, 7: 5, 9: 5, 11: 5, 13: 9})
        assert period_delta(data, END) == pytest.approx(1.0)

    @pytest.mark.parametrize(
        ("this_week", "last_week", "expected"),
        [(3, 3, 0.0), (2, 7, None), (7, 2, None), (0, 7, None), (7, 0, None), (0, 0, None)],
    )
    def test_needs_three_days_on_both_sides(
        self, this_week: int, last_week: int, expected: float | None
    ) -> None:
        data = series(dict.fromkeys([*range(this_week), *range(7, 7 + last_week)], 5.0))
        assert period_delta(data, END) == expected

    def test_window_edges(self) -> None:
        # 6 and 7 days ago fall on different sides; 14 days ago belongs to neither.
        # this: (1+1+4)/3 = 2. previous: (9+1+2)/3 = 4. delta -2
        data = series({0: 1, 1: 1, 6: 4, 7: 9, 8: 1, 13: 2, 14: 1000})
        assert period_delta(data, END) == pytest.approx(-2.0)

    def test_days_after_the_end_are_ignored(self) -> None:
        data = series({-1: 999, 0: 5, 1: 5, 2: 5, 7: 5, 8: 5, 9: 5})
        assert period_delta(data, END) == 0.0

    def test_custom_window_and_minimum(self) -> None:
        # window 2: this (4+6)/2 = 5, previous (1+1)/2 = 1 -> 4
        data = series({0: 4, 1: 6, 2: 1, 3: 1})
        assert period_delta(data, END, window=2, min_days=2) == pytest.approx(4.0)


class TestRollingPoints:
    def test_one_point_per_day_with_gaps_as_none(self) -> None:
        points = rolling_points(series({3: 4, 1: 8}), ago(3), END)
        assert [p.date for p in points] == [ago(3), ago(2), ago(1), END]
        assert [p.value for p in points] == [4, None, 8, None]
        # 4 | 4 | (4+8)/2 | (4+8)/2
        assert [p.avg for p in points] == [4.0, 4.0, 6.0, 6.0]

    def test_average_looks_back_past_the_first_point(self) -> None:
        # The first day shown still averages the 7 days ending on it: (2 + 4) / 2 = 3
        points = rolling_points(series({3: 2, 0: 4}), END, END)
        assert [(p.value, p.avg) for p in points] == [(4, 3.0)]

    def test_average_is_none_with_nothing_in_the_window(self) -> None:
        points = rolling_points(series({8: 5}), ago(2), END)
        # 8 days ago is inside the window ending 2 days ago, outside those ending later
        assert [p.avg for p in points] == [5.0, None, None]

    def test_empty_series_still_has_every_day(self) -> None:
        points = rolling_points({}, ago(29), END)
        assert len(points) == 30
        assert all(p.value is None and p.avg is None for p in points)

    def test_custom_window(self) -> None:
        points = rolling_points(series({2: 1, 1: 3, 0: 5}), ago(1), END, window=2)
        # (1+3)/2 = 2, (3+5)/2 = 4
        assert [p.avg for p in points] == [2.0, 4.0]


class TestLatest:
    def test_most_recent_on_or_before_the_end(self) -> None:
        assert latest(series({5: 1, 2: 7}), END) == (ago(2), 7)

    def test_the_end_day_counts(self) -> None:
        assert latest(series({2: 7, 0: 9}), END) == (END, 9)

    def test_ignores_later_days(self) -> None:
        assert latest(series({2: 7, -1: 9}), END) == (ago(2), 7)

    def test_a_recorded_zero_is_a_value(self) -> None:
        assert latest(series({2: 7, 1: 0}), END) == (ago(1), 0)

    def test_nothing_recorded(self) -> None:
        assert latest({}, END) is None
        assert latest(series({-1: 9}), END) is None


def test_inputs_are_not_modified() -> None:
    data = series({0: 1, 8: 2})
    before = dict(data)
    rolling_average(data, END, 7)
    period_delta(data, END)
    rolling_points(data, ago(10), END)
    latest(data, END)
    assert data == before
