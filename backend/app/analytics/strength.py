"""Volume, estimated 1RM and progressive overload."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from app.enums import OverloadStatus


@dataclass(frozen=True, slots=True)
class SetRecord:
    reps: int
    weight_kg: float
    rpe: float | None = None
    is_warmup: bool = False


@dataclass(frozen=True, slots=True)
class SessionStats:
    date: date
    volume_kg: float
    top_weight_kg: float
    e1rm_kg: float
    total_reps: int
    working_sets: int


@dataclass(frozen=True, slots=True)
class OverloadResult:
    status: OverloadStatus
    previous_date: date | None
    volume_delta_kg: float | None
    volume_delta_pct: float | None
    top_weight_delta_kg: float | None
    e1rm_delta_kg: float | None
    reps_delta: int | None


@dataclass(frozen=True, slots=True)
class NextTargetResult:
    weight_kg: float
    reps: int
    reason: str


def e1rm(weight_kg: float, reps: int) -> float:
    """Epley. A single rep is its own 1RM."""
    raise NotImplementedError


def session_stats(day: date, sets: Sequence[SetRecord]) -> SessionStats | None:
    """Working sets only. None if there are none. e1rm_kg is the best across sets."""
    raise NotImplementedError


def compare_sessions(current: SessionStats, previous: SessionStats | None) -> OverloadResult:
    """See 'Overload' in the design doc. Bodyweight (top weight 0 in both) compares total reps."""
    raise NotImplementedError


def next_target(sets: Sequence[SetRecord]) -> NextTargetResult | None:
    """Next session's target from the heaviest working set. See 'Next target' in the design doc."""
    raise NotImplementedError


def load_ratio(daily_volume: dict[date, float], end: date) -> float | None:
    """7-day volume over the mean weekly volume of the last 28 days, both ending on `end`.

    None when the first recorded session is under 21 days old or the 28-day volume is zero.
    Days without training count as zero here: no session is a known zero load.
    """
    raise NotImplementedError
