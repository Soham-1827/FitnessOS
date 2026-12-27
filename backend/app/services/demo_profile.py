"""The fictional person behind the demo data: meals, lifts, habits and calendar."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import time

from app.enums import EventKind, Focus, Level


@dataclass(frozen=True, slots=True)
class Dish:
    description: str
    calories: int
    protein_g: float
    carbs_g: float
    fat_g: float


@dataclass(frozen=True, slots=True)
class Lift:
    exercise: str
    sets: int
    reps: int
    current_kg: float
    weekly_step_kg: float


@dataclass(frozen=True, slots=True)
class DemoEvent:
    title: str
    kind: EventKind
    day: int  # relative to today
    at: time
    hours: float
    intensity: Level
    notes: str | None = None


MEALS: tuple[tuple[time, tuple[Dish, ...]], ...] = (
    (
        time(8, 10),
        (
            Dish("Oats, banana and whey", 480, 34, 62, 11),
            Dish("Three eggs on sourdough", 460, 27, 36, 22),
            Dish("Greek yoghurt, muesli, berries", 430, 29, 52, 12),
        ),
    ),
    (
        time(13, 5),
        (
            Dish("Chicken rice bowl", 690, 52, 76, 18),
            Dish("Paneer wrap and salad", 640, 31, 63, 28),
            Dish("Lentil soup, bread, feta", 590, 29, 74, 18),
            Dish("Tuna pasta", 670, 42, 82, 17),
        ),
    ),
    (
        time(16, 40),
        (
            Dish("Protein shake", 210, 34, 11, 4),
            Dish("Apple and peanut butter", 270, 7, 31, 15),
            Dish("Cottage cheese and crackers", 230, 19, 22, 7),
        ),
    ),
    (
        time(20, 5),
        (
            Dish("Salmon, potatoes, greens", 720, 43, 58, 33),
            Dish("Chilli with rice", 760, 44, 88, 23),
            Dish("Tofu stir-fry with noodles", 650, 30, 81, 21),
            Dish("Steak fajitas", 780, 49, 66, 34),
        ),
    ),
)

WATER: tuple[tuple[time, int], ...] = (
    (time(7, 20), 500),
    (time(9, 45), 250),
    (time(11, 30), 500),
    (time(14, 15), 500),
    (time(16, 0), 500),
    (time(18, 10), 500),
    (time(21, 0), 300),
)

LIFTS: Mapping[Focus, tuple[Lift, ...]] = {
    Focus.PUSH: (
        Lift("bench press", 4, 8, 77.5, 2.5),
        Lift("overhead press", 3, 8, 45, 1.25),
        Lift("incline dumbbell press", 3, 10, 26, 1),
        Lift("tricep pushdown", 3, 12, 27.5, 0),
    ),
    Focus.PULL: (
        Lift("deadlift", 3, 5, 130, 2.5),
        Lift("barbell row", 4, 8, 67.5, 2.5),
        Lift("pull up", 3, 8, 0, 0),
        Lift("bicep curl", 3, 12, 14, 0),
    ),
    Focus.LEGS: (
        Lift("squat", 4, 6, 105, 2.5),
        Lift("romanian deadlift", 3, 8, 85, 2.5),
        Lift("leg press", 3, 10, 160, 5),
        Lift("calf raise", 3, 12, 60, 0),
    ),
    Focus.UPPER: (
        Lift("incline bench press", 3, 10, 60, 2.5),
        Lift("lat pulldown", 3, 10, 57.5, 2.5),
        Lift("dumbbell row", 3, 10, 30, 1),
        Lift("lateral raise", 3, 15, 9, 0),
    ),
}

# The lift that goes backwards in its latest session, so the app has something to catch.
SLIPPED_LIFT = Lift("overhead press", 3, 6, 42.5, 0)

BUSY_DAYS_AGO = (9, 18)
NO_WATCH_DAYS_AGO = (20,)
NO_SLEEP_DAYS_AGO = (12,)
NO_MEALS_DAYS_AGO = (6, 15)
NO_CHECKIN_DAYS_AGO = (4, 11, 20, 24)
SKIPPED_RUN_DAYS_AGO = range(9, 13)

PAST_EVENTS = (
    DemoEvent("Quarterly review", EventKind.BUSY_DAY, -9, time(9), 9, Level.HIGH),
    DemoEvent("Release weekend", EventKind.BUSY_DAY, -18, time(8, 30), 11, Level.MEDIUM),
    DemoEvent("Birthday dinner", EventKind.LATE_DINNER, -5, time(20, 30), 3, Level.MEDIUM),
)

LATER_EVENTS = (
    DemoEvent("Dinner with the team", EventKind.LATE_DINNER, 4, time(20, 30), 3, Level.MEDIUM),
    DemoEvent("Certification exam", EventKind.EXAM, 7, time(10), 3, Level.HIGH),
    DemoEvent(
        "City 10K",
        EventKind.RACE,
        12,
        time(8, 30),
        2,
        Level.HIGH,
        "Goal: under 50 minutes. Bib pickup is the day before.",
    ),
)
