"""The normalised record both import formats produce, its units, its limits and its identity."""

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from hashlib import md5

from app.enums import HealthMetric, WorkoutKind

KJ_PER_KCAL = 4.184
KG_PER_LB = 0.45359237
KM_PER_MILE = 1.609344

ENERGY = {"kcal": 1.0, "cal": 1.0, "kj": 1 / KJ_PER_KCAL}
MASS = {"kg": 1.0, "g": 0.001, "lb": KG_PER_LB, "lbs": KG_PER_LB, "st": 14 * KG_PER_LB}
DISTANCE = {"km": 1.0, "m": 0.001, "mi": KM_PER_MILE, "yd": 0.0009144, "ft": 0.0003048}
RATE = {"count/min": 1.0, "bpm": 1.0}

UNITS: Mapping[HealthMetric, Mapping[str, float]] = {
    HealthMetric.STEPS: {"count": 1.0, "steps": 1.0},
    HealthMetric.ACTIVE_CALORIES: ENERGY,
    HealthMetric.RESTING_HEART_RATE: RATE,
    HealthMetric.HRV: {"ms": 1.0, "s": 1000.0},
    HealthMetric.WEIGHT: MASS,
    HealthMetric.SLEEP: {"hr": 1.0, "h": 1.0, "min": 1 / 60},
}

# The same limits the flat JSON shape enforces.
LIMITS: Mapping[HealthMetric, tuple[float, float]] = {
    HealthMetric.STEPS: (0, 200_000),
    HealthMetric.ACTIVE_CALORIES: (0, 20_000),
    HealthMetric.RESTING_HEART_RATE: (20, 200),
    HealthMetric.HRV: (0, 500),
    HealthMetric.WEIGHT: (20, 500),
    HealthMetric.SLEEP: (0, 24),
}
MAX_WORKOUT_MIN, MAX_WORKOUT_KCAL, MAX_WORKOUT_KM = 1440, 20_000, 1000

EARLIEST = date(1900, 1, 1)
CLOCK_SKEW = timedelta(days=1)

# First match wins.
WORKOUT_WORDS = (
    (WorkoutKind.STRENGTH, ("strength", "weight", "core training")),
    (
        WorkoutKind.MOBILITY,
        ("yoga", "pilates", "flexib", "stretch", "mobility", "mind", "cooldown"),
    ),
    (WorkoutKind.WALK, ("walk", "hik")),
    (WorkoutKind.RUN, ("run",)),
    (WorkoutKind.CYCLE, ("cycl", "bik")),
    (WorkoutKind.SWIM, ("swim",)),
)


@dataclass(frozen=True, slots=True)
class Sample:
    record_hash: str
    metric: HealthMetric
    source_name: str
    value: float
    start_at: datetime
    end_at: datetime
    local_date: date


@dataclass(frozen=True, slots=True)
class WorkoutSample:
    kind: WorkoutKind
    name: str
    started_at: datetime
    duration_min: float | None
    calories: float | None
    distance_km: float | None

    @property
    def external_hash(self) -> str:
        """The same run reaches us from an export and from the phone. Kind and start identify it."""
        return digest(["workout", self.kind, self.started_at.replace(microsecond=0).isoformat()])


def digest(parts: Iterable[object]) -> str:
    joined = "|".join(str(part) for part in parts)
    return md5(joined.encode("utf-8", "replace"), usedforsecurity=False).hexdigest()


def convert(value: float, unit: str | None, factors: Mapping[str, float]) -> float | None:
    factor = factors.get((unit or "").strip().lower())
    return None if factor is None or not math.isfinite(value) else value * factor


def canonical(metric: HealthMetric, value: float, unit: str | None) -> float | None:
    """The value in our unit, or None if the unit is unknown or the number is implausible."""
    converted = convert(value, unit, UNITS[metric])
    low, high = LIMITS[metric]
    if converted is None or not low <= converted <= high:
        return None
    return round(converted, 4)


def within(value: float | None, high: float) -> float | None:
    """A workout detail we can trust, or nothing. A bad detail should not cost the workout."""
    if value is None or not math.isfinite(value) or not 0 <= value <= high:
        return None
    return round(value, 3)


def plausible(moment: date, now: datetime) -> bool:
    return EARLIEST <= moment <= (now + CLOCK_SKEW).date()


def as_number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float | str):
        return None
    try:
        number = float(raw)
    except (ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def as_moment(raw: object) -> datetime | None:
    """`2024-01-15 08:30:00 +0530`, or ISO 8601. The result is aware unless no offset was given."""
    if not isinstance(raw, str) or not 10 <= len(raw) <= 40:
        return None
    text = raw.strip()
    if len(text) > 20 and text[19] == " ":  # fromisoformat refuses the space before the offset
        text = text[:19] + text[20:]
    try:
        moment = datetime.fromisoformat(text)
        return moment if moment.tzinfo is None else _check_convertible(moment)
    except (ValueError, OverflowError):
        return None


def _check_convertible(moment: datetime) -> datetime:
    """Year 1 with a positive offset is a valid datetime that no other timezone can express."""
    moment.astimezone(UTC)
    return moment


def workout_kind(name: str) -> WorkoutKind:
    lowered = name.lower()
    for kind, words in WORKOUT_WORDS:
        if any(word in lowered for word in words):
            return kind
    return WorkoutKind.OTHER
