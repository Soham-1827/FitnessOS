"""Volume, estimated 1RM and progressive overload."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from app.enums import OverloadStatus

EPSILON = 1e-9

# Overload thresholds, as fractions. See "Overload" in the design doc.
E1RM_UP, VOLUME_UP = 0.01, 0.025
E1RM_DOWN, VOLUME_DOWN = -0.025, -0.10

WEIGHT_STEP_KG = 2.5
RPE_ADD_WEIGHT = 8.0
RPE_REPEAT = 9.5

LOAD_WINDOW_DAYS = 28
LOAD_MIN_HISTORY_DAYS = 21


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


FIRST_SESSION = OverloadResult(OverloadStatus.FIRST, None, None, None, None, None, None)


def e1rm(weight_kg: float, reps: int) -> float:
    """Epley. A single rep is its own 1RM."""
    return weight_kg if reps == 1 else weight_kg * (1 + reps / 30)


def session_stats(day: date, sets: Sequence[SetRecord]) -> SessionStats | None:
    """Working sets only. None if there are none. e1rm_kg is the best across sets."""
    working = [s for s in sets if not s.is_warmup]
    if not working:
        return None
    return SessionStats(
        date=day,
        volume_kg=sum(s.reps * s.weight_kg for s in working),
        top_weight_kg=max(s.weight_kg for s in working),
        e1rm_kg=max(e1rm(s.weight_kg, s.reps) for s in working),
        total_reps=sum(s.reps for s in working),
        working_sets=len(working),
    )


def compare_sessions(current: SessionStats, previous: SessionStats | None) -> OverloadResult:
    """See 'Overload' in the design doc. Bodyweight (top weight 0 in both) compares total reps."""
    if previous is None:
        return FIRST_SESSION
    volume_change = _change(current.volume_kg, previous.volume_kg)
    return OverloadResult(
        status=_status(current, previous),
        previous_date=previous.date,
        volume_delta_kg=current.volume_kg - previous.volume_kg,
        volume_delta_pct=None if volume_change is None else volume_change * 100,
        top_weight_delta_kg=current.top_weight_kg - previous.top_weight_kg,
        e1rm_delta_kg=current.e1rm_kg - previous.e1rm_kg,
        reps_delta=current.total_reps - previous.total_reps,
    )


def _change(current: float, previous: float) -> float | None:
    return (current - previous) / previous if previous > 0 else None


def _status(current: SessionStats, previous: SessionStats) -> OverloadStatus:
    top_delta = current.top_weight_kg - previous.top_weight_kg
    e1rm_change = _change(current.e1rm_kg, previous.e1rm_kg)
    volume_change = _change(current.volume_kg, previous.volume_kg)

    if e1rm_change is None or volume_change is None:
        # The previous session was bodyweight only.
        if top_delta > 0:
            return OverloadStatus.PROGRESSED
        return _compare_reps(current.total_reps, previous.total_reps)
    if e1rm_change >= E1RM_UP - EPSILON or (
        volume_change >= VOLUME_UP - EPSILON and top_delta >= 0
    ):
        return OverloadStatus.PROGRESSED
    if e1rm_change <= E1RM_DOWN + EPSILON or (
        volume_change <= VOLUME_DOWN + EPSILON and top_delta <= 0
    ):
        return OverloadStatus.REGRESSED
    return OverloadStatus.HELD


def _compare_reps(current: int, previous: int) -> OverloadStatus:
    if current == previous:
        return OverloadStatus.HELD
    return OverloadStatus.PROGRESSED if current > previous else OverloadStatus.REGRESSED


def next_target(sets: Sequence[SetRecord]) -> NextTargetResult | None:
    """Next session's target from the heaviest working set. See 'Next target' in the design doc."""
    working = [s for s in sets if not s.is_warmup]
    if not working:
        return None
    weight = max(s.weight_kg for s in working)
    heaviest = [s for s in working if s.weight_kg == weight]
    reps = max(s.reps for s in heaviest)
    rpe = max((s.rpe for s in heaviest if s.rpe is not None), default=None)

    if weight == 0:
        return NextTargetResult(0, reps + 1, f"Bodyweight: add a rep to last time's {reps}.")
    if rpe is None:
        return NextTargetResult(
            weight, reps + 1, "No RPE logged last time: add a rep before adding weight."
        )
    if rpe >= RPE_REPEAT:
        return NextTargetResult(
            weight, reps, f"RPE {rpe:g} was close to the limit: repeat it before moving up."
        )
    if rpe > RPE_ADD_WEIGHT:
        return NextTargetResult(
            weight, reps + 1, f"RPE {rpe:g} left little in reserve: add a rep, not weight."
        )
    return NextTargetResult(
        weight + WEIGHT_STEP_KG, reps, f"RPE {rpe:g} left room: add {WEIGHT_STEP_KG:g} kg."
    )


def load_ratio(daily_volume: dict[date, float], end: date) -> float | None:
    """7-day volume over the mean weekly volume of the last 28 days, both ending on `end`.

    None when the first recorded session is under 21 days old or the 28-day volume is zero.
    Days without training count as zero here: no session is a known zero load.
    """
    recorded = [day for day in daily_volume if day <= end]
    if not recorded or (end - min(recorded)).days < LOAD_MIN_HISTORY_DAYS:
        return None
    month = _volume_between(daily_volume, end, LOAD_WINDOW_DAYS)
    if month <= 0:
        return None
    return _volume_between(daily_volume, end, 7) / (month / 4)


def _volume_between(daily_volume: dict[date, float], end: date, window: int) -> float:
    start = end - timedelta(days=window - 1)
    return sum(volume for day, volume in daily_volume.items() if start <= day <= end)
