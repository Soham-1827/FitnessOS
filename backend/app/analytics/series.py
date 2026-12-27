"""Rolling averages and deltas over sparse daily series.

A Series holds recorded days only. A missing day is unknown and is never treated as zero.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean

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
    start = end - timedelta(days=window - 1)
    values = [value for day, value in series.items() if start <= day <= end]
    return Average(fmean(values) if values else None, len(values))


def period_delta(series: Series, end: date, window: int = 7, min_days: int = 3) -> float | None:
    """This window's average minus the previous window's. None if either has < min_days days."""
    current = rolling_average(series, end, window)
    previous = rolling_average(series, end - timedelta(days=window), window)
    if current.value is None or previous.value is None:
        return None
    if min(current.days, previous.days) < min_days:
        return None
    return current.value - previous.value


def rolling_points(series: Series, start: date, end: date, window: int = 7) -> list[Point]:
    """One point per calendar day from start to end inclusive, gaps included as None."""
    days = (start + timedelta(days=offset) for offset in range((end - start).days + 1))
    return [Point(day, series.get(day), rolling_average(series, day, window).value) for day in days]


def latest(series: Series, end: date) -> tuple[date, float] | None:
    """Most recent recorded value on or before `end`."""
    recorded = [day for day in series if day <= end]
    if not recorded:
        return None
    newest = max(recorded)
    return newest, series[newest]
