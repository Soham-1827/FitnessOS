"""Rule engine: readiness + plan + events in the next 48 hours -> one concrete adjustment."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.enums import Action, Band, EventKind, Focus, Intensity, Level


@dataclass(frozen=True, slots=True)
class Planned:
    name: str
    focus: Focus
    intensity: Intensity


@dataclass(frozen=True, slots=True)
class UpcomingEvent:
    title: str
    kind: EventKind
    hours_until: float  # negative while in progress
    intensity: Level
    is_today: bool


@dataclass(frozen=True, slots=True)
class Targets:
    calories: int
    carbs_g: int
    water_ml: int


@dataclass(frozen=True, slots=True)
class Session:
    name: str
    focus: Focus
    intensity: Intensity
    duration_min: int | None
    steps: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Change:
    key: str  # calories, carbs_g, water_ml
    label: str
    base: float
    adjusted: float
    unit: str


@dataclass(frozen=True, slots=True)
class AdjustmentResult:
    rule: str  # race, recover, travel, busy, moderate, late_dinner, keep
    action: Action
    headline: str
    rationale: str
    session: Session | None
    changes: tuple[Change, ...]


def decide_adjustment(
    band: Band | None,
    planned: Planned | None,
    events: Sequence[UpcomingEvent],
    targets: Targets,
) -> AdjustmentResult:
    """First matching rule in the design doc wins. Deterministic and total: always returns."""
    raise NotImplementedError
