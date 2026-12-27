from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from app.analytics.series import Series

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True, slots=True)
class StreakResult:
    current: int
    best: int


def streak(series: Series, met: Callable[[float], bool], today: date) -> StreakResult:
    """Consecutive days for which `met(value)` holds, ending today or yesterday.

    Today counts if already met. If not met yet it is ignored and does not break the streak.
    A missing earlier day does break it. Days after `today` are ignored.
    """
    hits = {day for day, value in series.items() if day <= today and met(value)}
    end = today if today in hits else today - ONE_DAY
    ends_of_runs = [day for day in hits if day + ONE_DAY not in hits]
    best = max((_run_length(hits, day) for day in ends_of_runs), default=0)
    return StreakResult(current=_run_length(hits, end), best=best)


def _run_length(hits: set[date], end: date) -> int:
    length = 0
    while end - ONE_DAY * length in hits:
        length += 1
    return length
