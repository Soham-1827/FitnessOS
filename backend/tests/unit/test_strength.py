from datetime import date, timedelta

import pytest

from app.analytics.strength import (
    SessionStats,
    SetRecord,
    compare_sessions,
    e1rm,
    load_ratio,
    next_target,
    session_stats,
)
from app.enums import OverloadStatus

DAY = date(2026, 3, 18)
LAST_WEEK = DAY - timedelta(days=7)


@pytest.mark.parametrize(
    ("weight", "reps", "expected"),
    [
        pytest.param(100, 1, 100.0, id="one rep is its own max, not 103.3"),
        pytest.param(100, 2, 106.67, id="100 x (1 + 2/30)"),
        pytest.param(80, 10, 106.67, id="80 x (1 + 10/30)"),
        pytest.param(100, 5, 116.67, id="100 x (1 + 5/30)"),
        pytest.param(60, 30, 120.0, id="60 x (1 + 30/30)"),
        pytest.param(0, 12, 0.0, id="bodyweight"),
    ],
)
def test_e1rm(weight: float, reps: int, expected: float) -> None:
    assert e1rm(weight, reps) == pytest.approx(expected, abs=0.01)


class TestSessionStats:
    def test_straight_sets(self) -> None:
        stats = session_stats(DAY, [SetRecord(10, 80)] * 3)
        assert stats is not None
        assert stats.date == DAY
        assert stats.volume_kg == pytest.approx(2400)  # 3 x 10 x 80
        assert stats.top_weight_kg == 80
        assert stats.e1rm_kg == pytest.approx(106.67, abs=0.01)
        assert stats.total_reps == 30
        assert stats.working_sets == 3

    def test_warm_ups_are_excluded_from_everything(self) -> None:
        # The heaviest weight here is a (mislabelled) warm-up, so it must not set the top weight
        sets = [SetRecord(10, 40, is_warmup=True), SetRecord(1, 200, is_warmup=True)]
        stats = session_stats(DAY, [*sets, SetRecord(5, 100)])
        assert stats is not None
        assert (stats.volume_kg, stats.top_weight_kg) == (500, 100)
        assert (stats.total_reps, stats.working_sets) == (5, 1)
        assert stats.e1rm_kg == pytest.approx(116.67, abs=0.01)

    def test_best_e1rm_need_not_come_from_the_heaviest_set(self) -> None:
        # 100 x 1 -> 100; 90 x 10 -> 90 x 4/3 = 120
        stats = session_stats(DAY, [SetRecord(1, 100), SetRecord(10, 90)])
        assert stats is not None
        assert stats.top_weight_kg == 100
        assert stats.e1rm_kg == pytest.approx(120)
        assert stats.volume_kg == pytest.approx(1000)  # 100 + 900

    def test_bodyweight(self) -> None:
        stats = session_stats(DAY, [SetRecord(8, 0), SetRecord(6, 0)])
        assert stats is not None
        assert (stats.volume_kg, stats.top_weight_kg, stats.e1rm_kg) == (0, 0, 0)
        assert stats.total_reps == 14

    @pytest.mark.parametrize("sets", [[], [SetRecord(10, 40, is_warmup=True)]])
    def test_none_without_working_sets(self, sets: list[SetRecord]) -> None:
        assert session_stats(DAY, sets) is None


def stats(
    volume: float = 1000, top: float = 80, best: float = 100, reps: int = 30, day: date = DAY
) -> SessionStats:
    return SessionStats(day, volume, top, best, reps, 3)


BEFORE = stats(day=LAST_WEEK)  # volume 1000, top weight 80, e1RM 100

PROGRESSED, HELD, REGRESSED = (
    OverloadStatus.PROGRESSED,
    OverloadStatus.HELD,
    OverloadStatus.REGRESSED,
)


@pytest.mark.parametrize(
    ("current", "expected"),
    [
        pytest.param(stats(), HELD, id="identical"),
        # e1RM: progressed at +1%, regressed at -2.5%
        pytest.param(stats(best=101.0), PROGRESSED, id="e1rm +1.00%"),
        pytest.param(stats(best=101.01), PROGRESSED, id="e1rm +1.01%"),
        pytest.param(stats(best=100.99), HELD, id="e1rm +0.99%"),
        pytest.param(stats(best=97.5), REGRESSED, id="e1rm -2.50%"),
        pytest.param(stats(best=97.49), REGRESSED, id="e1rm -2.51%"),
        pytest.param(stats(best=97.51), HELD, id="e1rm -2.49%"),
        # Volume: progressed at +2.5% unless the top weight dropped
        pytest.param(stats(volume=1025), PROGRESSED, id="volume +2.5%"),
        pytest.param(stats(volume=1026), PROGRESSED, id="volume +2.6%"),
        pytest.param(stats(volume=1024), HELD, id="volume +2.4%"),
        pytest.param(stats(volume=1025, top=82.5), PROGRESSED, id="volume +2.5%, heavier"),
        pytest.param(stats(volume=1200, top=77.5), HELD, id="volume +20% but lighter"),
        # Volume: regressed at -10% unless the top weight rose
        pytest.param(stats(volume=900), REGRESSED, id="volume -10%"),
        pytest.param(stats(volume=899), REGRESSED, id="volume -10.1%"),
        pytest.param(stats(volume=901), HELD, id="volume -9.9%"),
        pytest.param(stats(volume=900, top=77.5), REGRESSED, id="volume -10%, lighter"),
        pytest.param(stats(volume=700, top=82.5), HELD, id="volume -30% but heavier"),
        # Both sides match: progressed wins
        pytest.param(stats(volume=600, best=105), PROGRESSED, id="e1rm up, volume down"),
        pytest.param(stats(volume=1600, best=92), PROGRESSED, id="volume up, e1rm down"),
    ],
)
def test_overload_thresholds(current: SessionStats, expected: OverloadStatus) -> None:
    assert compare_sessions(current, BEFORE).status is expected


@pytest.mark.parametrize(
    ("previous", "current", "expected"),
    [
        # Percentages that do not land on exact floats must still count as "exactly at"
        pytest.param(
            stats(volume=2400), stats(volume=2460), PROGRESSED, id="2400 -> 2460 is +2.5%"
        ),
        pytest.param(stats(volume=1840), stats(volume=1656), REGRESSED, id="1840 -> 1656 is -10%"),
        pytest.param(stats(best=110), stats(best=111.1), PROGRESSED, id="110 -> 111.1 is +1%"),
        pytest.param(stats(best=120), stats(best=117), REGRESSED, id="120 -> 117 is -2.5%"),
    ],
)
def test_thresholds_survive_floating_point(
    previous: SessionStats, current: SessionStats, expected: OverloadStatus
) -> None:
    assert compare_sessions(current, previous).status is expected


def test_overload_deltas() -> None:
    result = compare_sessions(stats(1100, 82.5, 103, 33), BEFORE)
    assert result.previous_date == LAST_WEEK
    assert result.volume_delta_kg == pytest.approx(100)
    assert result.volume_delta_pct == pytest.approx(10.0)  # percent, not 0.10
    assert result.top_weight_delta_kg == pytest.approx(2.5)
    assert result.e1rm_delta_kg == pytest.approx(3)
    assert result.reps_delta == 3


def test_first_session_has_nothing_to_compare_with() -> None:
    result = compare_sessions(stats(), None)
    assert result.status is OverloadStatus.FIRST
    assert result.previous_date is None
    assert result.volume_delta_kg is None
    assert result.volume_delta_pct is None
    assert result.top_weight_delta_kg is None
    assert result.e1rm_delta_kg is None
    assert result.reps_delta is None


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [(24, 27, PROGRESSED), (100, 101, PROGRESSED), (24, 24, HELD), (24, 23, REGRESSED)],
)
def test_bodyweight_compares_total_reps(before: int, after: int, expected: OverloadStatus) -> None:
    result = compare_sessions(stats(0, 0, 0, after), stats(0, 0, 0, before, LAST_WEEK))
    assert result.status is expected
    assert result.reps_delta == after - before


def test_adding_weight_to_a_bodyweight_lift_is_progress() -> None:
    result = compare_sessions(stats(240, 10, 12.67, 24), stats(0, 0, 0, 24, LAST_WEEK))
    assert result.status is PROGRESSED
    assert result.volume_delta_pct is None  # no percentage of zero
    assert result.top_weight_delta_kg == pytest.approx(10)


def test_dropping_to_bodyweight_is_a_regression() -> None:
    result = compare_sessions(stats(0, 0, 0, 24), stats(240, 10, 12.67, 24, LAST_WEEK))
    assert result.status is REGRESSED
    assert result.volume_delta_pct == pytest.approx(-100)


class TestNextTarget:
    @pytest.mark.parametrize(
        ("rpe", "weight", "reps"),
        [
            pytest.param(6, 82.5, 10, id="easy adds 2.5 kg"),
            pytest.param(8, 82.5, 10, id="rpe 8 still adds 2.5 kg"),
            pytest.param(8.5, 80, 11, id="rpe 8.5 adds a rep"),
            pytest.param(9, 80, 11, id="rpe 9 adds a rep"),
            pytest.param(9.5, 80, 10, id="rpe 9.5 repeats"),
            pytest.param(10, 80, 10, id="rpe 10 repeats"),
            pytest.param(None, 80, 11, id="unknown adds a rep"),
        ],
    )
    def test_weighted(self, rpe: float | None, weight: float, reps: int) -> None:
        target = next_target([SetRecord(10, 80, rpe)] * 3)
        assert target is not None
        assert (target.weight_kg, target.reps) == (weight, reps)
        assert target.reason.strip()

    @pytest.mark.parametrize("rpe", [None, 7, 9])
    def test_bodyweight_adds_a_rep(self, rpe: float | None) -> None:
        target = next_target([SetRecord(8, 0, rpe)] * 3)
        assert target is not None
        assert (target.weight_kg, target.reps) == (0, 9)

    def test_comes_from_the_heaviest_working_set(self) -> None:
        # The light back-off set was all-out, but the 100 kg set at RPE 7 decides
        sets = [SetRecord(5, 100, 7), SetRecord(12, 70, 10), SetRecord(3, 60, is_warmup=True)]
        target = next_target(sets)
        assert target is not None
        assert (target.weight_kg, target.reps) == (102.5, 5)

    def test_ignores_a_heavier_warm_up(self) -> None:
        target = next_target([SetRecord(1, 120, is_warmup=True), SetRecord(5, 100, 9.5)])
        assert target is not None
        assert (target.weight_kg, target.reps) == (100, 5)

    @pytest.mark.parametrize("sets", [[], [SetRecord(5, 60, is_warmup=True)]])
    def test_none_without_working_sets(self, sets: list[SetRecord]) -> None:
        assert next_target(sets) is None


class TestLoadRatio:
    """7-day volume divided by (28-day volume / 4)."""

    @staticmethod
    def ratio(volumes: dict[int, float]) -> float | None:
        return load_ratio({DAY - timedelta(days=d): v for d, v in volumes.items()}, DAY)

    def test_even_training_is_one(self) -> None:
        # 1000 a week for 4 weeks: 1000 / (4000 / 4) = 1
        assert self.ratio({2: 1000, 9: 1000, 16: 1000, 23: 1000}) == pytest.approx(1.0)

    def test_a_big_week(self) -> None:
        # 3000 / ((3000 + 1000 + 1000 + 1000) / 4 = 1500) = 2
        assert self.ratio({2: 3000, 9: 1000, 16: 1000, 23: 1000}) == pytest.approx(2.0)

    def test_weeks_off_count_as_zero_load(self) -> None:
        # 1000 / ((1000 + 1000) / 4 = 500) = 2
        assert self.ratio({0: 1000, 22: 1000}) == pytest.approx(2.0)

    def test_nothing_this_week(self) -> None:
        assert self.ratio({10: 1000, 25: 1000}) == 0.0

    def test_window_edges(self) -> None:
        # 6 days ago is in the 7-day window, 7 is not; 27 is in the 28-day window, 28 is not.
        # 7-day: 600. 28-day: 600 + 700 + 1100 = 2400, a week = 600. Ratio 1
        assert self.ratio({6: 600, 7: 700, 27: 1100, 28: 50_000}) == pytest.approx(1.0)

    def test_needs_21_days_of_history(self) -> None:
        # First session 21 days ago is old enough: 100 / ((100 + 100) / 4 = 50) = 2
        assert self.ratio({0: 100, 21: 100}) == pytest.approx(2.0)
        assert self.ratio({0: 100, 20: 100}) is None

    def test_history_older_than_the_window_still_counts_as_history(self) -> None:
        # 100 / (100 / 4 = 25) = 4
        assert self.ratio({0: 100, 90: 100}) == pytest.approx(4.0)

    def test_none_without_volume_in_28_days(self) -> None:
        assert self.ratio({}) is None
        assert self.ratio({40: 1000}) is None
        assert self.ratio({3: 0, 25: 0}) is None

    def test_later_sessions_are_ignored(self) -> None:
        assert self.ratio({-1: 9999, 2: 1000, 9: 1000, 16: 1000, 23: 1000}) == pytest.approx(1.0)
