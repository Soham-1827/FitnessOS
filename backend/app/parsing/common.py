"""Pieces shared by the quick-add parsers.

Every pattern works on one line of at most 300 characters and uses bounded repeats, so no input can
make it backtrack for long.
"""

import re
import unicodedata
from collections.abc import Sequence

from app.errors import AppError

# A number that stands alone: not the tail of a longer one, not negative, not part of a word.
NUMBER = r"(?<![\w.,\-])(\d{1,6}(?:\.\d{1,3})?|\.\d{1,2})"
KG_PER_LB = 0.45359237
KM_PER_MILE = 1.609344

MASS_UNIT = r"(kgs?|kilos?|lbs?|pounds?)\b"

EXAMPLES = {
    "water": ("drank 500ml water", "2 glasses of water", "water 0.5l"),
    "meal": (
        "ate chicken rice bowl 650 cal 45g protein",
        "lunch: paneer wrap 520 kcal 28g protein",
        "oats 350 cal p20 c50 f8",
    ),
    "sets": ("bench press 3x10 80kg", "squat 5x5 @ 100kg rpe 8", "pull ups 3x8"),
    "body": ("weight 78.4kg", "slept 7h 30m", "slept 7.5h"),
    "cardio": ("ran 5km 27min", "walked 3 km", "cycled 45 min"),
    "any": (
        "drank 500ml water",
        "ate chicken rice bowl 650 cal 45g protein",
        "bench press 3x10 80kg",
    ),
}


def compiled(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE | re.ASCII)


def not_understood(message: str, topic: str = "any") -> AppError:
    hints: Sequence[str] = EXAMPLES[topic]
    return AppError("not_understood", message, 422, hints=hints)


def clean(text: str) -> str:
    """One line, single spaces, no control or invisible characters."""
    printable = "".join(
        " " if char.isspace() or unicodedata.category(char).startswith("C") else char
        for char in text
    )
    return " ".join(printable.replace("×", "x").split()).strip(" !?;").rstrip(".")


def to_kg(value: float, unit: str) -> float:
    pounds = unit.lower().startswith(("lb", "pound"))
    return round(value * KG_PER_LB, 2) if pounds else value


def plain(value: float) -> str:
    """78.40 becomes "78.4" and 500.0 becomes "500"."""
    return f"{round(value, 2):g}"
