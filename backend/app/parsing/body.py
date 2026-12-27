"""Water, body weight and sleep."""

from app.parsing.common import MASS_UNIT, NUMBER, compiled, not_understood, plain, to_kg
from app.schemas.logs import SleepEntry, WaterEntry, WeightEntry

# Checked in order by prefix, so "l" comes last.
ML_PER_UNIT = (
    (("ml", "millilit"), 1.0),
    (("cl", "centilit"), 10.0),
    (("oz", "fl", "ounce"), 29.5735),
    (("glass",), 250.0),
    (("cup",), 240.0),
    (("bottle",), 500.0),
    (("l",), 1000.0),
)
VOLUME_UNIT = (
    r"(ml|millilit(?:er|re)s?|cl|centilit(?:er|re)s?|l|lit(?:er|re)s?"
    r"|fl\.? ?oz|oz|ounces?|glass(?:es)?|cups?|bottles?)"
)
VERB = r"(?:i )?(?:drank |drink |had )?"
WATER_AFTER = compiled(rf"{VERB}(?:{NUMBER}|an?|one) ?{VOLUME_UNIT} ?(?:of )?water")
WATER_BEFORE = compiled(rf"{VERB}water ?[:=]? ?{NUMBER} ?{VOLUME_UNIT}")
MENTIONS_WATER = compiled(r".{0,60}\bwater\b.{0,60}")
MENTIONS_CALORIES = compiled(r"\d ?k?cal")
MAX_WATER_ML = 5000

WEIGHT = compiled(
    r"(?:my |i )?(?:body ?weight|weight|weighed|weigh)(?: in)?(?: at| is)? ?[:=]? ?"
    rf"{NUMBER} ?{MASS_UNIT}"
)
MENTIONS_WEIGHT = compiled(r"(?:my |i )?(?:body ?weight|weight|weighed|weigh)\b.{0,40}")
MIN_WEIGHT_KG, MAX_WEIGHT_KG = 25, 400

SLEEP = compiled(
    r"(?:i )?(?:slept|sleep|asleep)(?: for)? ?[:=]? ?"
    r"(?:(\d{1,2}(?:\.\d{1,2})?) ?h(?:ours?|rs?)?(?: ?(?:and )?(\d{1,2}) ?m(?:in(?:ute)?s?)?)?"
    r"|(\d{1,2}):(\d{2})(?: ?h(?:ours?|rs?)?)?)"
)
MENTIONS_SLEEP = compiled(r"(?:i )?(?:slept|sleep|asleep)\b.{0,40}")
MAX_SLEEP_H = 20


def parse_water(text: str) -> WaterEntry | None:
    match = WATER_AFTER.fullmatch(text) or WATER_BEFORE.fullmatch(text)
    if match is None:
        if MENTIONS_WATER.fullmatch(text) and not MENTIONS_CALORIES.search(text):
            raise not_understood("How much water? Give an amount such as 500 ml.", "water")
        return None
    number, unit = match.groups()
    amount = round(float(number or 1) * _ml_per(unit))
    if not 0 < amount <= MAX_WATER_ML:
        raise not_understood(f"Water must be between 1 and {MAX_WATER_ML} ml.", "water")
    return WaterEntry(summary=f"Water, {amount} ml", amount_ml=amount)


def _ml_per(unit: str) -> float:
    lowered = unit.lower()
    return next(ml for prefixes, ml in ML_PER_UNIT if lowered.startswith(prefixes))


def parse_weight(text: str) -> WeightEntry | None:
    match = WEIGHT.fullmatch(text)
    if match is None:
        if MENTIONS_WEIGHT.fullmatch(text):
            raise not_understood("What did you weigh? Include kg or lb.", "body")
        return None
    kilos = to_kg(float(match[1]), match[2])
    if not MIN_WEIGHT_KG <= kilos <= MAX_WEIGHT_KG:
        raise not_understood(
            f"Body weight must be between {MIN_WEIGHT_KG} and {MAX_WEIGHT_KG} kg.", "body"
        )
    return WeightEntry(summary=f"Weight, {plain(kilos)} kg", weight_kg=kilos)


def parse_sleep(text: str) -> SleepEntry | None:
    match = SLEEP.fullmatch(text)
    if match is None:
        if MENTIONS_SLEEP.fullmatch(text):
            raise not_understood("How long did you sleep? For example 7h 30m.", "body")
        return None
    hours = float(match[1] or match[3])
    minutes = int(match[2] or match[4] or 0)
    total = round(hours + minutes / 60, 2)
    if minutes >= 60 or not 0 < total <= MAX_SLEEP_H:
        raise not_understood(f"Sleep must be between 0 and {MAX_SLEEP_H} hours.", "body")
    whole, rest = divmod(round(total * 60), 60)
    spoken = f"{whole} h {rest} min" if rest else f"{whole} h"
    return SleepEntry(summary=f"Slept {spoken}", hours=total)
