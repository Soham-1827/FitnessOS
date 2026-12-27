"""Rolling averages and deltas over sparse daily series.

A Series holds recorded days only. A missing day is unknown and is never treated as zero.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

Series = Mapping[date, float]


@dataclass(frozen=True, slots=True)
class Average:
    value: float | None
    days: int


@dataclass(frozen=True, slots=True)
class Point:
    date: date
    value: float | None
    avg: float | None


def rolling_average(series: Series, end: date, window: int) -> Average:
    """Mean of recorded values in the `window` days ending on `end`, inclusive."""
    raise NotImplementedError


def period_delta(series: Series, end: date, window: int = 7, min_days: int = 3) -> float | None:
    """This window's average minus the previous window's. None if either has < min_days days."""
    raise NotImplementedError


def rolling_points(series: Series, start: date, end: date, window: int = 7) -> list[Point]:
    """One point per calendar day from start to end inclusive, gaps included as None."""
    raise NotImplementedError


def latest(series: Series, end: date) -> tuple[date, float] | None:
    """Most recent recorded value on or before `end`."""
    raise NotImplementedError
