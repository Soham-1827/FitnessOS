from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from app.analytics.series import Series


@dataclass(frozen=True, slots=True)
class StreakResult:
    current: int
    best: int


def streak(series: Series, met: Callable[[float], bool], today: date) -> StreakResult:
    """Consecutive days for which `met(value)` holds, ending today or yesterday.

    Today counts if already met. If not met yet it is ignored and does not break the streak.
    A missing earlier day does break it. Days after `today` are ignored.
    """
    raise NotImplementedError
