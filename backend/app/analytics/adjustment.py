"""Rule engine: readiness + plan + events in the next 48 hours -> one concrete adjustment."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.enums import Action, Band, EventKind, Focus, Intensity, Level

RACE_WINDOW_H = 48
NEAR_WINDOW_H = 24
RACE_CARBS_FACTOR = 1.2
EXTRA_WATER_ML = 500
EVENING_SHARE = 0.30
SHORT_SESSION_MIN = 20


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
    heavy = planned is not None and planned.intensity is Intensity.HEAVY
    race = _nearest(events, {EventKind.RACE}, RACE_WINDOW_H)
    travel = _nearest(events, {EventKind.FLIGHT, EventKind.TRIP}, NEAR_WINDOW_H)
    busy = _nearest(events, {EventKind.EXAM, EventKind.BUSY_DAY}, NEAR_WINDOW_H)
    dinner = _dinner_today(events)

    if race:
        return _for_race(race, planned, targets)
    if band is Band.RECOVER and planned and planned.intensity is not Intensity.REST:
        return _for_recovery(planned)
    if travel and planned and heavy:
        return _for_travel(travel, planned, targets)
    if busy and planned and heavy:
        return _for_busy_day(busy, planned)
    if band is Band.MODERATE and planned and heavy:
        return _for_moderate(planned)
    if dinner:
        return _for_late_dinner(dinner, planned, targets)
    return _keep(band, planned)


def _nearest(
    events: Sequence[UpcomingEvent], kinds: set[EventKind], window_h: float
) -> UpcomingEvent | None:
    matching = [
        event
        for event in events
        if event.kind in kinds and event.hours_until <= window_h and not _already_travelled(event)
    ]
    return min(matching, key=lambda event: event.hours_until, default=None)


def _already_travelled(event: UpcomingEvent) -> bool:
    """A trip counts on the day it starts, so a week away does not cancel every heavy session."""
    travel = event.kind in {EventKind.FLIGHT, EventKind.TRIP}
    return travel and event.hours_until < 0 and not event.is_today


def _dinner_today(events: Sequence[UpcomingEvent]) -> UpcomingEvent | None:
    """Only while it is still ahead: once dinner starts there is nothing left to hold back."""
    dinners = [e for e in events if e.kind is EventKind.LATE_DINNER and e.is_today]
    return min((e for e in dinners if e.hours_until > 0), key=lambda e: e.hours_until, default=None)


def _when(event: UpcomingEvent) -> str:
    if event.hours_until < 0:
        return "is under way"
    if event.hours_until < 1:
        return "starts within the hour"
    return f"is {event.hours_until:.0f} h away"


def _easy_session(name: str, *steps: str) -> Session:
    return Session(name, Focus.MOBILITY, Intensity.EASY, SHORT_SESSION_MIN, steps)


def _mobility() -> Session:
    return _easy_session(
        "Mobility",
        "5 min easy walk or bike",
        "10 min hips, ankles and upper back",
        "5 min slow breathing, lying down",
    )


def _more_water(targets: Targets) -> Change:
    adjusted = targets.water_ml + EXTRA_WATER_ML
    return Change("water_ml", "Water", targets.water_ml, adjusted, "ml")


def _for_race(event: UpcomingEvent, planned: Planned | None, targets: Targets) -> AdjustmentResult:
    carbs = round(targets.carbs_g * RACE_CARBS_FACTOR / 10) * 10
    resting = planned is not None and planned.intensity is Intensity.REST
    return AdjustmentResult(
        rule="race",
        action=Action.KEEP if resting else Action.SWAP,
        headline="Rest and eat for the race" if resting else "Only 20 min of easy movement today",
        rationale=(
            f"{event.title} {_when(event)}. Training now adds fatigue you cannot recover from in "
            "time, so eat more carbs, drink more and trim fat to keep calories level."
        ),
        session=_rest_session() if resting else _race_movement(),
        changes=(
            Change("carbs_g", "Carbs", targets.carbs_g, carbs, "g"),
            _more_water(targets),
        ),
    )


def _race_movement() -> Session:
    return _easy_session(
        "Easy movement",
        "15 min walk, spin or jog at a pace you can talk through",
        "5 min leg swings and ankle circles",
        "Stop there, even if it feels too short",
    )


def _for_recovery(planned: Planned) -> AdjustmentResult:
    if planned.intensity is Intensity.EASY:
        return AdjustmentResult(
            rule="recover",
            action=Action.REST,
            headline="Take today off",
            rationale=f"Your readiness is low enough that even {planned.name} costs more than it "
            "gives. Move it to a day you have recovered.",
            session=_rest_session(),
            changes=(),
        )
    return AdjustmentResult(
        rule="recover",
        action=Action.SWAP,
        headline=f"Swap {planned.name} for 20 min of mobility",
        rationale="Your readiness is in the recovery band. Hard training today would dig the hole "
        "deeper, so keep it light and lift when the numbers come back.",
        session=_mobility(),
        changes=(),
    )


def _for_travel(event: UpcomingEvent, planned: Planned, targets: Targets) -> AdjustmentResult:
    return AdjustmentResult(
        rule="travel",
        action=Action.SWAP,
        headline=f"Swap {planned.name} for 20 min of mobility",
        rationale=(
            f"{event.title} {_when(event)}. A heavy session pays off when you can move and sleep "
            f"well afterwards, and a travel day rarely allows either. Drink {EXTRA_WATER_ML} ml "
            "more than usual."
        ),
        session=_mobility(),
        changes=(_more_water(targets),),
    )


def _for_busy_day(event: UpcomingEvent, planned: Planned) -> AdjustmentResult:
    return AdjustmentResult(
        rule="busy",
        action=Action.REDUCE,
        headline=f"{planned.name}: main lift only",
        rationale=(
            f"{event.title} {_when(event)}. One lift keeps the habit and the strength without "
            "using up the energy you need for it."
        ),
        session=Session(
            name=f"{planned.name}, main lift only",
            focus=planned.focus,
            intensity=Intensity.MODERATE,
            duration_min=30,
            steps=(
                "Warm up, then do the main lift at your usual weight",
                "60% of your usual sets: 3 instead of 5",
                "Skip the accessory work and leave",
            ),
        ),
        changes=(),
    )


def _for_moderate(planned: Planned) -> AdjustmentResult:
    return AdjustmentResult(
        rule="moderate",
        action=Action.REDUCE,
        headline=f"{planned.name}, with a third fewer sets",
        rationale="Your readiness is middling: good enough to train, not to push. Keep the lifts "
        "and cut the volume.",
        session=Session(
            name=planned.name,
            focus=planned.focus,
            intensity=Intensity.MODERATE,
            duration_min=45,
            steps=(
                "Same lifts as planned",
                "Drop a third of the sets: 3 becomes 2, 6 becomes 4",
                "Stop each set at RPE 7, with three reps left",
            ),
        ),
        changes=(),
    )


def _for_late_dinner(
    event: UpcomingEvent, planned: Planned | None, targets: Targets
) -> AdjustmentResult:
    held_back = round(targets.calories * EVENING_SHARE / 10) * 10
    before = targets.calories - held_back
    return AdjustmentResult(
        rule="late_dinner",
        action=Action.KEEP,
        headline=f"Hold back {held_back} kcal for tonight",
        rationale=(
            f"{event.title} {_when(event)}. Train as planned and stay near {before} kcal until "
            "then, so dinner fits your day instead of topping it."
        ),
        session=_as_planned(planned),
        changes=(Change("calories", "Calories before dinner", targets.calories, before, "kcal"),),
    )


def _keep(band: Band | None, planned: Planned | None) -> AdjustmentResult:
    if planned is None:
        headline = "Nothing planned today"
        rationale = "An easy walk is enough. Add a session to your weekly plan to get more here."
    elif planned.intensity is Intensity.REST:
        headline = "Rest day"
        rationale = "Nothing in the next 48 hours changes that. Let the week's training settle."
    elif band is None:
        headline = f"{planned.name} as planned"
        rationale = (
            "There is no sleep or HRV for today, so this follows your plan. Go by how the "
            "warm-up feels."
        )
    else:
        headline = f"{planned.name} as planned"
        rationale = "Your readiness supports it and nothing in the next 48 hours gets in the way."
    return AdjustmentResult("keep", Action.KEEP, headline, rationale, _as_planned(planned), ())


def _as_planned(planned: Planned | None) -> Session:
    if planned is None:
        steps = ("Optional: 30 min at a pace you can talk through",)
        return Session("Easy walk", Focus.CARDIO, Intensity.EASY, 30, steps)
    if planned.intensity is Intensity.REST:
        return _rest_session()
    return Session(planned.name, planned.focus, planned.intensity, None, ())


def _rest_session() -> Session:
    return Session("Rest", Focus.REST, Intensity.REST, None, ("Walk if you want to. No training.",))
