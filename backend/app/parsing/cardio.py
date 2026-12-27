"""Runs, walks, rides and swims."""

from app.enums import WorkoutKind
from app.parsing.common import KM_PER_MILE, compiled, not_understood, plain
from app.schemas.logs import CardioEntry

VERBS = {
    WorkoutKind.RUN: ("ran", "run", "running", "jogged", "jog"),
    WorkoutKind.WALK: ("walked", "walk", "hiked", "hike"),
    WorkoutKind.CYCLE: ("cycled", "cycle", "biked", "bike", "rode", "ride"),
    WorkoutKind.SWIM: ("swam", "swim", "swum"),
}
KIND_BY_VERB = {verb: kind for kind, verbs in VERBS.items() for verb in verbs}
LABELS = {
    WorkoutKind.RUN: "Run",
    WorkoutKind.WALK: "Walk",
    WorkoutKind.CYCLE: "Ride",
    WorkoutKind.SWIM: "Swim",
}
# Faster than this over a whole session means a typo.
MAX_KMH = {
    WorkoutKind.RUN: 25,
    WorkoutKind.WALK: 10,
    WorkoutKind.CYCLE: 70,
    WorkoutKind.SWIM: 8,
}
MAX_KM, MAX_MINUTES = 500, 1440
CLEARLY_METRES = 200  # "1500m" is a distance, "30m" could be minutes

CARDIO = compiled(rf"(?:i )?({'|'.join(KIND_BY_VERB)})\b ?(?:for )?(.{{0,60}})")
PART = compiled(
    r"(?:(?:in|for|and) )?"
    r"(?:(?P<h>\d{1,2}(?:\.\d{1,2})?) ?h(?:ours?|rs?)?(?: ?(?P<hm>\d{1,2}) ?m(?:in(?:ute)?s?)?)?"
    r"|(?P<min>\d{1,4}(?:\.\d{1,2})?) ?min(?:ute)?s?"
    r"|(?P<km>\d{1,4}(?:\.\d{1,3})?) ?k(?:ms?|ilomet(?:er|re)s?)?"
    r"|(?P<mi>\d{1,4}(?:\.\d{1,3})?) ?mi(?:les?)?"
    r"|(?P<m>\d{1,5}) ?m(?:et(?:er|re)s?)?)(?![a-z0-9.])[ ,]*"
)


def parse_cardio(text: str) -> CardioEntry | None:
    match = CARDIO.fullmatch(text)
    if match is None:
        return None
    kind = KIND_BY_VERB[match[1].lower()]
    distance, minutes = _measures(match[2])
    if distance is None and minutes is None:
        raise not_understood("How far or how long? For example 5 km or 30 min.", "cardio")
    _check(kind, distance, minutes)
    parts = [
        LABELS[kind],
        *([] if distance is None else [f"{plain(distance)} km"]),
        *([] if minutes is None else [f"{plain(minutes)} min"]),
    ]
    return CardioEntry(
        summary=", ".join(parts), activity=kind, distance_km=distance, duration_min=minutes
    )


def _measures(rest: str) -> tuple[float | None, float | None]:
    """Distance and duration in either order. Anything left over means we did not understand."""
    distances: list[float] = []
    durations: list[float] = []
    position = 0
    while position < len(rest):
        part = PART.match(rest, position)
        if part is None:
            return None, None
        found = part.groupdict()
        if found["h"]:
            durations.append(round(float(found["h"]) * 60 + int(found["hm"] or 0), 2))
        elif found["min"]:
            durations.append(float(found["min"]))
        else:
            distances.append(_kilometres(found))
        position = part.end()
    if len(distances) > 1 or len(durations) > 1:
        return None, None
    return next(iter(distances), None), next(iter(durations), None)


def _kilometres(found: dict[str, str | None]) -> float:
    if found["km"]:
        return float(found["km"])
    if found["mi"]:
        return round(float(found["mi"]) * KM_PER_MILE, 3)
    metres = float(found["m"] or 0)
    if metres < CLEARLY_METRES:
        raise not_understood("Is that metres or minutes? Write km or min.", "cardio")
    return metres / 1000


def _check(kind: WorkoutKind, distance: float | None, minutes: float | None) -> None:
    if distance is not None and not 0 < distance <= MAX_KM:
        raise not_understood(f"Distance must be between 0 and {MAX_KM} km.", "cardio")
    if minutes is not None and not 0 < minutes <= MAX_MINUTES:
        raise not_understood("Duration must be between 0 and 24 hours.", "cardio")
    if distance and minutes and distance / (minutes / 60) > MAX_KMH[kind]:
        raise not_understood("That pace looks like a typo. Check the distance and time.", "cardio")
